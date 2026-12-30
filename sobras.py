"""Apaga as sobras que o recorte deixou (pedaços soltos, separados da peça)."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

VISIVEL = 18  # transparência a partir da qual o ponto conta como parte de um pedaço


def _pedacos(peca):
    alfa = np.array(peca.getchannel("A"))
    rotulos, quantos = ndimage.label(alfa > VISIVEL, structure=np.ones((3, 3)))
    return alfa, rotulos, quantos


def _sem(peca, alfa, rotulos, apagar):
    marcados = np.isin(rotulos, list(apagar))
    # Pega também a "sombra" em volta, sem tocar nos pedaços que ficam.
    area = ndimage.binary_dilation(marcados, iterations=3)
    area &= ~((rotulos > 0) & ~marcados)
    alfa[area] = 0
    # Pontinhos quase invisíveis que restam fariam a peça continuar pequena.
    restos, _ = ndimage.label(alfa > VISIVEL, structure=np.ones((3, 3)))
    tamanhos = np.bincount(restos.ravel())
    ciscos = np.flatnonzero(tamanhos < tamanhos[1:].max(initial=0) / 1000)
    alfa[np.isin(restos, ciscos[ciscos > 0])] = 0
    nova = peca.copy()
    nova.putalpha(Image.fromarray(alfa))
    return nova


def apagar_soltos_na_borda(peca):
    """Apaga pedaços que encostam na borda da foto e são bem menores que a peça."""
    alfa, rotulos, quantos = _pedacos(peca)
    if quantos < 2:
        return peca
    tamanhos = np.bincount(rotulos.ravel())[1:]
    na_borda = np.unique(np.concatenate(
        [rotulos[0], rotulos[-1], rotulos[:, 0], rotulos[:, -1]]))
    # Pedaço grande pode ser outra peça de um kit: esse fica.
    apagar = [int(r) for r in na_borda if r and tamanhos[r - 1] < tamanhos.max() / 2]
    return _sem(peca, alfa, rotulos, apagar) if apagar else peca


def apagar_pedaco(peca, x, y):
    """Apaga o pedaço clicado. Devolve None se não há o que apagar ali."""
    alfa, rotulos, quantos = _pedacos(peca)
    if quantos < 2:  # nunca apaga a única coisa que sobrou
        return None
    raio = max(8, max(peca.size) // 80)  # folga para acertar peças finas
    topo, esquerda = max(y - raio, 0), max(x - raio, 0)
    janela = rotulos[topo:y + raio + 1, esquerda:x + raio + 1]
    linhas, colunas = np.nonzero(janela)
    if not linhas.size:
        return None
    mais_perto = np.argmin((linhas + topo - y) ** 2 + (colunas + esquerda - x) ** 2)
    return _sem(peca, alfa, rotulos, [int(janela[linhas[mais_perto], colunas[mais_perto]])])


def limpar(peca, automatico=True, cliques=()):
    """Aplica a limpeza automática e depois cada clique, na ordem."""
    if automatico:
        peca = apagar_soltos_na_borda(peca)
    for x, y in cliques:
        peca = apagar_pedaco(peca, x, y) or peca
    return peca


def pintar(peca, original, tracos):
    """Aplica as pinceladas: cada uma devolve a foto original ou apaga.

    Um traço é (modo, raio, pontos), com tudo de 0 a 1 em relação à foto
    (o raio em relação à largura). O modo é False (restaurar), True (apagar)
    ou "area" (clique que restaura a parte inteira que falta ali).
    """
    if not tracos:
        return peca
    nova = peca.copy()
    largura, altura = nova.size
    for apagar, raio, pontos in tracos:
        if apagar == "area":
            area = area_apagada(original, peca, *pontos[0])
            if area is not None:
                nova.paste(original, (0, 0), area)
            continue
        r = max(raio * largura, 1)
        pontos = [(x * largura, y * altura) for x, y in pontos]
        area = Image.new("L", nova.size, 0)
        desenho = ImageDraw.Draw(area)
        if len(pontos) > 1:
            desenho.line(pontos, fill=255, width=round(2 * r), joint="curve")
        for x, y in (pontos[0], pontos[-1]):
            desenho.ellipse((x - r, y - r, x + r, y + r), fill=255)
        nova.paste((0, 0, 0, 0) if apagar else original, (0, 0), area)
    return nova


SUMIDO = 8  # transparência abaixo da qual a parte sumiu por inteiro
BRANCO = 235  # acima disso é o fundo branco em volta: não volta
ESCURO = 200  # tom (0 preto, 255 branco) abaixo do qual não é fundo claro


def _parte_em(falta, x, y):
    """O pedaço de "falta" em volta do ponto, ou None."""
    rotulos, _ = ndimage.label(ndimage.binary_opening(falta, iterations=2))
    altura, largura = rotulos.shape
    px = min(max(int(x * largura), 0), largura - 1)
    py = min(max(int(y * altura), 0), altura - 1)
    raio = max(6, largura // 100)  # folga para acertar partes finas
    topo, esquerda = max(py - raio, 0), max(px - raio, 0)
    janela = rotulos[topo:py + raio + 1, esquerda:px + raio + 1]
    linhas, colunas = np.nonzero(janela)
    if not linhas.size:
        return None
    perto = np.argmin((linhas + topo - py) ** 2 + (colunas + esquerda - px) ** 2)
    area = rotulos == janela[linhas[perto], colunas[perto]]
    return None if area.mean() > 0.6 else area  # quase a foto toda é o fundo


def area_apagada(original, peca, x, y):
    """A parte que falta na peça em volta do ponto clicado (x e y de 0 a 1).

    Devolve uma máscara, ou None se não há parte apagada ali.
    """
    alfa = np.asarray(peca.getchannel("A"))
    # Primeiro o que o recorte deixou meio transparente: é o caso mais comum.
    tom = np.asarray(original.convert("L"))
    area = _parte_em((alfa > SUMIDO) & (alfa < 250) & (tom < BRANCO), x, y)
    if area is None:  # sumiu por inteiro: procura o que é mais escuro que o fundo
        area = _parte_em((alfa <= SUMIDO) & (tom < ESCURO), x, y)
    if area is None:
        return None
    # A abertura come 2 pontos da borda: devolve.
    area = ndimage.binary_dilation(area, iterations=2) & (alfa < 255) & (tom < BRANCO)
    return Image.fromarray(area.astype("uint8") * 255)
