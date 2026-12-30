"""Monta as imagens: a peça em cima e a tabela de compatibilidade embaixo.

Formato "uma": peça e tabela completa na mesma foto.
Formato "duas": a primeira mostra a peça e os carros; a segunda, os detalhes.
Formato "auto": escolhe "duas" quando a letra ficaria pequena em uma só.
"""
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

TAMANHO = 1200
FORMATOS = ("auto", "uma", "duas")
BRANCO = (255, 255, 255)
MARINHO = (1, 52, 118)
VERDE = (140, 198, 63)
TEXTO = (22, 24, 29)
CINZA = (88, 92, 100)
ZEBRA = (240, 242, 245)
LINHA = (205, 209, 216)

LOGO = Path(__file__).with_name("marca") / "logo.png"
BASE = 1180  # onde a tabela termina
CABECALHO = 92  # faixa azul + risco verde
ALTURA_MAXIMA = 690  # da tabela, na foto que também tem a peça
# Se você colocar um arquivo "fonte.ttf" na pasta do programa, ele é usado.
FONTE_PROPRIA = Path(__file__).with_name("fonte.ttf")
BAHNSCHRIFT = Path("C:/Windows/Fonts/bahnschrift.ttf")

ANOS = r"(?:(?:19|20)\d\d(?: a (?:19|20)\d\d| em diante)?|até (?:19|20)\d\d)"
ANOS_NO_FIM = re.compile(rf"\s({ANOS}(?: / {ANOS})*)$")
ANOS_ENTRE_PARENTESES = re.compile(r"\s*\(([^()]*(?:19|20)\d\d[^()]*)\)$")


def _fonte(tamanho, peso="SemiBold Condensed"):
    for caminho in (FONTE_PROPRIA, BAHNSCHRIFT, Path("C:/Windows/Fonts/arialbd.ttf")):
        if caminho.exists():
            fonte = ImageFont.truetype(str(caminho), tamanho)
            if caminho == BAHNSCHRIFT:
                fonte.set_variation_by_name(peso)
            return fonte
    return ImageFont.load_default(tamanho)


def abrir_foto(caminho):
    """Abre a foto, endireita fotos de celular e mantém a transparência."""
    return ImageOps.exif_transpose(Image.open(caminho)).convert("RGBA")


def caixa_util(foto, margem=15):
    """Área da foto sem a sobra transparente ou branca, para a peça aparecer maior."""
    inteira = (0, 0, *foto.size)
    largura, altura = foto.size
    alfa = foto.getchannel("A")
    if alfa.getextrema()[0] < 255:
        caixa = alfa.point(lambda v: 255 if v > 18 else 0).getbbox()
    else:
        cantos = [(0, 0), (largura - 1, 0), (0, altura - 1), (largura - 1, altura - 1)]
        if any(min(foto.getpixel(c)[:3]) < 240 for c in cantos):
            return inteira
        cores = foto.convert("RGB")
        diferenca = ImageChops.difference(cores, Image.new("RGB", foto.size, "white"))
        caixa = diferenca.convert("L").point(lambda v: 255 if v > 18 else 0).getbbox()
    if not caixa:
        return inteira
    return (max(caixa[0] - margem, 0), max(caixa[1] - margem, 0),
            min(caixa[2] + margem, largura), min(caixa[3] + margem, altura))


# ---------- o que está escrito ----------

def _grupos(linhas):
    """Transforma as linhas em [{"nome", "anos", "detalhes": [(texto, anos)]}]."""
    grupos = []
    for linha in (l.strip() for l in linhas):
        if not linha:
            continue
        marca, traco, resto = linha.partition(" - ")
        if traco:
            m = ANOS_NO_FIM.search(resto)
            modelo, anos = (resto[:m.start()], m.group(1)) if m else (resto, "")
            grupos.append({"nome": f"{marca} {modelo}".upper(), "anos": anos, "detalhes": []})
        elif grupos and not ANOS_NO_FIM.search(linha):  # motor do carro de cima
            for parte in linha.split("|"):
                m = ANOS_ENTRE_PARENTESES.search(parte.strip())
                texto = parte.strip()[:m.start()] if m else parte.strip()
                grupos[-1]["detalhes"].append((texto, m.group(1) if m else ""))
        else:
            grupos.append({"nome": linha.upper(), "anos": "", "detalhes": []})
    return grupos


def _quebrar(texto, fonte, largura):
    partes = []
    for palavra in texto.split():
        tentativa = f"{partes[-1]} {palavra}" if partes else palavra
        if partes and fonte.getlength(tentativa) <= largura:
            partes[-1] = tentativa
        else:
            partes.append(palavra)
    return partes


def _medir(grupos, k, largura, detalhar):
    """Monta os blocos da tabela na escala k (ou None, se uma palavra não couber)."""
    nome = _fonte(int(42 * k), "Bold Condensed")
    anos = _fonte(int(42 * k))
    motor = _fonte(int(34 * k), "Condensed")
    util = largura - 60
    blocos = []
    for g in grupos:
        linhas = []  # (texto à esquerda, fonte, cor, recuo, texto à direita, fonte, cor)
        livre = util - (anos.getlength(g["anos"]) + 30 if g["anos"] else 0)
        junto = livre >= util * 0.5
        partes = _quebrar(g["nome"], nome, livre if junto else util)
        for i, parte in enumerate(partes):
            direita = g["anos"] if junto and i == 0 else ""
            linhas.append((parte, nome, MARINHO, 0, direita, anos, TEXTO))
        if not junto:
            linhas += [(p, anos, TEXTO, 0, "", anos, TEXTO)
                       for p in _quebrar(g["anos"], anos, util)]
        for texto, proprios in (g["detalhes"] if detalhar else []):
            reserva = motor.getlength(proprios) + 30 if proprios else 0
            for i, parte in enumerate(_quebrar(texto, motor, util - 30 - reserva)):
                linhas.append((parte, motor, TEXTO, 30, proprios if i == 0 else "", motor, CINZA))
        if any(f.getlength(t) + r + (fd.getlength(d) if d else 0) > util
               for t, f, _, r, d, fd, _ in linhas):
            return None
        blocos.append(linhas)
    return blocos


def _altura(blocos, k):
    return sum(int((18 + 46 * len(b)) * k) for b in blocos)


def _escalar(grupos, altura, largura=1140, detalhar=True, maximo=1.5, minimo=0.5):
    """Devolve (k, blocos) com a maior letra em que a tabela cabe (ou None)."""
    # Cada carro ocupa ao menos 64 pontos: se nem isso cabe, nem precisa medir.
    if len(grupos) * 64 * minimo > altura:
        return None
    # Busca pela metade: a letra menor sempre ocupa menos espaço.
    baixo, alto, melhor = 0, int((maximo - minimo) / 0.02 + 0.001), None
    while baixo <= alto:
        meio = (baixo + alto) // 2
        k = minimo + 0.02 * meio
        blocos = _medir(grupos, k, largura, detalhar)
        if blocos and _altura(blocos, k) <= altura:
            melhor, baixo = (k, blocos), meio + 1
        else:
            alto = meio - 1
    return melhor


def _primeira_pagina(linhas, formato):
    """Decide o formato e devolve o plano da foto que leva a peça."""
    grupos = _grupos(linhas)
    detalhes = any(g["detalhes"] for g in grupos)
    if formato != "duas":
        # Em uma foto só, o motor precisa de pelo menos 40 pontos e o carro de 42.
        minimo = 0.5 if formato == "uma" else 1.18 if detalhes else 1.0
        tudo = _escalar(grupos, ALTURA_MAXIMA, minimo=minimo)
        if tudo:
            return {"tabela": tudo, "rodape": "", "duas": False}
        if formato == "uma":
            raise ValueError("A lista é grande demais para uma foto. Use duas fotos.")
    rodape = "Veja os motores na próxima foto" if detalhes else ""
    resumo = _escalar(grupos, ALTURA_MAXIMA - (60 if rodape else 0), detalhar=False,
                      maximo=1.15 if len(grupos) > 2 else 1.45, minimo=0.85)
    if not resumo:
        rodape = "Veja a lista completa na próxima foto"
    return {"tabela": resumo, "rodape": rodape, "duas": True}


def _topo(plano):
    tabela = plano["tabela"]
    altura = _altura(tabela[1], tabela[0]) if tabela else 0
    return BASE - (60 if plano["rodape"] else 0) - altura - CABECALHO


# ---------- o desenho ----------

def _encaixe(foto, plano):
    """Devolve (recorte da foto, x, y, largura, altura) de onde a peça é desenhada."""
    x1, y1, x2, y2 = 40, 130, 1160, _topo(plano) - 30
    caixa = caixa_util(foto)
    largura, altura = caixa[2] - caixa[0], caixa[3] - caixa[1]
    escala = min((x2 - x1) / largura, (y2 - y1) / altura)
    w, h = max(round(largura * escala), 1), max(round(altura * escala), 1)
    return caixa, x1 + (x2 - x1 - w) // 2, y1 + (y2 - y1 - h) // 2, w, h


def ponto_na_foto(foto, x, y, linhas=(), formato="auto"):
    """Converte um ponto da primeira imagem em ponto da foto (None se for fora)."""
    caixa, px, py, w, h = _encaixe(foto, _primeira_pagina(linhas, formato))
    if not (px <= x < px + w and py <= y < py + h):
        return None
    return (int(caixa[0] + (x - px) * (caixa[2] - caixa[0]) / w),
            int(caixa[1] + (y - py) * (caixa[3] - caixa[1]) / h))


def logo(escala=1):
    """A logo no tamanho e no lugar (canto de cima, à direita) usados nas imagens."""
    if not LOGO.exists():
        return None, None
    figura = Image.open(LOGO).convert("RGBA")
    figura = figura.resize((320 * escala, round(320 * escala * figura.height / figura.width)), Image.LANCZOS)
    return figura, (850 * escala, 22 * escala)


def _tela():
    tela = Image.new("RGB", (TAMANHO, TAMANHO), BRANCO)
    figura, lugar = logo()
    if figura:
        tela.paste(figura, lugar, figura)
    return tela


def _cabecalho(desenho, y, texto):
    desenho.rectangle((0, y, TAMANHO, y + 84), fill=MARINHO)
    desenho.rectangle((0, y + 84, TAMANHO, y + CABECALHO), fill=VERDE)
    desenho.text((60, y + 43), texto, font=_fonte(52, "Bold Condensed"), fill=BRANCO, anchor="lm")


def _tabela(desenho, tabela, y, x=30, largura=1140, zebra=0):
    k, blocos = tabela
    for i, linhas in enumerate(blocos, zebra):
        h = int((18 + 46 * len(linhas)) * k)
        if i % 2 == 0:
            desenho.rectangle((x, y, x + largura, y + h), fill=ZEBRA)
        for j, (texto, fonte, cor, recuo, direita, fonte_d, cor_d) in enumerate(linhas):
            meio = y + int((32 + 46 * j) * k)
            desenho.text((x + 30 + recuo, meio), texto, font=fonte, fill=cor, anchor="lm")
            if direita:
                desenho.text((x + largura - 30, meio), direita, font=fonte_d, fill=cor_d, anchor="rm")
        y += h
        desenho.line((x, y, x + largura, y), fill=LINHA, width=2)


def _foto_com_peca(foto, plano):
    tela = _tela()
    caixa, x, y, w, h = _encaixe(foto, plano)
    peca = foto.crop(caixa).resize((w, h), Image.LANCZOS)
    tela.paste(peca, (x, y), peca)
    desenho = ImageDraw.Draw(tela)
    topo = _topo(plano)
    if plano["tabela"] or plano["rodape"]:
        _cabecalho(desenho, topo, "COMPATIBILIDADE")
    if plano["tabela"]:
        _tabela(desenho, plano["tabela"], topo + CABECALHO)
    if plano["rodape"]:
        desenho.text((600, BASE - 28), plano["rodape"], font=_fonte(38), fill=MARINHO, anchor="mm")
    return tela


def _foto_dos_detalhes(foto, grupos):
    tela = _tela()
    miniatura = ImageOps.contain(foto.crop(caixa_util(foto)), (290, 170), Image.LANCZOS)
    tela.paste(miniatura, (40 + (290 - miniatura.width) // 2, 20 + (170 - miniatura.height) // 2),
               miniatura)
    desenho = ImageDraw.Draw(tela)
    detalhes = any(g["detalhes"] for g in grupos)
    _cabecalho(desenho, 205, "MOTORES E ANOS" if detalhes else "COMPATIBILIDADE")
    y, altura = 205 + CABECALHO, BASE - 205 - CABECALHO
    uma = _escalar(grupos, altura, minimo=0.5)
    if uma and uma[0] >= 1.0:  # letra boa em uma coluna: não precisa dividir
        _tabela(desenho, uma, y)
        return tela
    # Duas colunas: procura, perto do meio, o corte em que a letra fica maior.
    pesos = [1 + len(g["detalhes"]) for g in grupos]
    cortes = sorted(range(1, len(grupos)),
                    key=lambda c: abs(sum(pesos[:c]) - sum(pesos[c:])))[:3]
    melhor = None
    for corte in cortes:
        a = _escalar(grupos[:corte], altura, 570, minimo=0.45)
        b = _escalar(grupos[corte:], altura, 570, minimo=0.45)
        if a and b and (not melhor or min(a[0], b[0]) > melhor[0]):
            melhor = (min(a[0], b[0]), corte)
    if uma and (not melhor or uma[0] >= melhor[0]):
        _tabela(desenho, uma, y)
        return tela
    if not melhor:
        raise ValueError("A lista é grande demais para caber na imagem.")
    k, corte = melhor
    _tabela(desenho, (k, _medir(grupos[:corte], k, 570, True)), y, 20, 570)
    _tabela(desenho, (k, _medir(grupos[corte:], k, 570, True)), y, 610, 570, zebra=corte)
    return tela


def montar_paginas(foto, linhas, formato="auto"):
    """Recebe a foto (já aberta) e as linhas; devolve uma ou duas imagens prontas."""
    plano = _primeira_pagina(linhas, formato)
    paginas = [_foto_com_peca(foto, plano)]
    if plano["duas"] and _grupos(linhas):
        paginas.append(_foto_dos_detalhes(foto, _grupos(linhas)))
    return paginas


def salvar(imagem, caminho_original):
    """Salva em uma pasta "prontas" ao lado da foto, sem apagar nada."""
    original = Path(caminho_original)
    pasta = original.parent / "prontas"
    pasta.mkdir(exist_ok=True)
    destino = pasta / f"{original.stem}_compat.jpg"
    numero = 2
    while destino.exists():
        destino = pasta / f"{original.stem}_compat_{numero}.jpg"
        numero += 1
    imagem.save(destino, quality=95)
    return destino
