"""Apaga as sobras que o recorte deixou (pedaços soltos, separados da peça)."""
import numpy as np
from PIL import Image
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
