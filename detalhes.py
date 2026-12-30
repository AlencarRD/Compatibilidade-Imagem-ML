"""Monta a imagem de detalhes de peça usada.

A peça fica no meio; cada detalhe marcado ganha um círculo vermelho na peça,
ligado por duas linhas a um círculo grande com a foto de perto.
"""
import itertools
import math

from PIL import Image, ImageChops, ImageDraw, ImageOps

import imagem

MAXIMO = 4
VERMELHO = (239, 65, 54)
ESCALA = 2  # desenha no dobro e reduz no fim, para círculos e linhas ficarem lisos
# A caixa "DETALHES" e a logo mudam de lugar quando isso deixa a peça maior.
# A primeira opção de cada lista é a preferida (à direita, em cima).
TITULO = (500, 175)  # largura e altura da caixa
CANTOS_TITULO = [(660, 40), (40, 40), (350, 40), (660, 985), (350, 985), (40, 985)]
LOGO_LARGURA = 270
GRADE = 4  # o encaixe é calculado numa imagem 4 vezes menor, para ser rápido

# Para cada quantidade, os lugares (x, y, diâmetro) dos detalhes.
LAYOUTS = {
    0: [],
    1: [(600, 930, 480)],
    2: [(300, 945, 470), (900, 945, 470)],
    3: [(205, 200, 370), (205, 995, 370), (995, 995, 370)],
    4: [(205, 200, 370), (200, 1000, 360), (600, 1000, 360), (1000, 1000, 360)],
}


def _logo(escala):
    """A logo da Skina no tamanho dela (None se o arquivo não existir)."""
    if not imagem.LOGO.exists():
        return None
    logo = Image.open(imagem.LOGO).convert("RGBA")
    largura = LOGO_LARGURA * escala
    return logo.resize((largura, round(largura * logo.height / logo.width)), Image.LANCZOS)


def _opcoes_da_logo(titulo, altura):
    """Onde a logo pode ficar, em ordem de preferência, para uma posição do título."""
    x1, y1, x2, y2 = titulo
    junto = [(x1 + (x2 - x1 - LOGO_LARGURA) // 2 + 115, y2 + 20 if y1 < 600 else y1 - altura - 20),
             (x1 - LOGO_LARGURA - 15, y1 + 40), (x2 + 15, y1 + 40)]
    baixo = 1170 - altura
    return junto + [(890, 50), (40, 50), (465, 50), (465, baixo), (40, baixo), (890, baixo)]


def _livre_de(retangulo, lugares, folga=12):
    """O retângulo está dentro da imagem e não encosta em nenhum círculo?"""
    x1, y1, x2, y2 = retangulo
    if x1 < 20 or y1 < 20 or x2 > imagem.TAMANHO - 20 or y2 > imagem.TAMANHO - 20:
        return False
    return all(math.dist((x, y), (min(max(x, x1), x2), min(max(y, y1), y2))) >= d / 2 + folga
               for x, y, d in lugares)


def _maior_encaixe(silhueta, ocupado):
    """Maior (largura, altura, x, y) em que a silhueta não toca no que está ocupado."""
    lado = imagem.TAMANHO // GRADE
    desvios = (0, -10, 10, -22, 22, -38, 38, -55, 55)
    menor, maior = 0.0, min(285 / silhueta.width, 250 / silhueta.height)
    melhor = None
    for _ in range(9):  # busca pela metade: cada passo acerta mais o tamanho
        escala = (menor + maior) / 2
        w, h = max(round(silhueta.width * escala), 1), max(round(silhueta.height * escala), 1)
        forma = silhueta.resize((w, h))
        achado = next(((w, h, (lado - w) // 2 + dx, (lado - h) // 2 + dy)
                       for dy in desvios for dx in desvios
                       if 0 <= (lado - w) // 2 + dx <= lado - w and 0 <= (lado - h) // 2 + dy <= lado - h
                       and not ImageChops.multiply(ocupado.crop(
                           ((lado - w) // 2 + dx, (lado - h) // 2 + dy,
                            (lado - w) // 2 + dx + w, (lado - h) // 2 + dy + h)), forma).getbbox()), None)
        if achado:
            menor, melhor = escala, achado
        else:
            maior = escala
    return melhor


def planejar(peca, lugares):
    """Escolhe onde ficam o título, a logo e a peça.

    Devolve (título, logo ou None, (largura, altura, x, y) da peça), em 1200 pontos.
    """
    logo = _logo(1)
    altura_logo = logo.height if logo else 0
    lado = imagem.TAMANHO // GRADE
    silhueta = peca.getchannel("A").point(lambda v: 255 if v > 18 else 0)
    silhueta.thumbnail((600, 600))
    encolher = lambda r: [round(v / GRADE) for v in r]

    base = Image.new("L", (lado, lado), 255)  # 255 = a peça não pode entrar aqui
    desenho = ImageDraw.Draw(base)
    desenho.rectangle(encolher((30, 30, 1170, 1170)), fill=0)
    for x, y, d in lugares:
        raio = d / 2 + 30
        desenho.ellipse(encolher((x - raio, y - raio, x + raio, y + raio)), fill=255)

    melhor = None
    for x, y in CANTOS_TITULO:
        titulo = (x, y, x + TITULO[0], y + TITULO[1])
        if not _livre_de(titulo, lugares):
            continue
        opcoes = [None]
        if logo:
            opcoes = []
            for lx, ly in _opcoes_da_logo(titulo, altura_logo):
                caixa = (lx, ly, lx + LOGO_LARGURA, ly + altura_logo)
                sobre_titulo = (caixa[0] < titulo[2] + 10 and caixa[2] > titulo[0] - 10
                                and caixa[1] < titulo[3] + 10 and caixa[3] > titulo[1] - 10)
                if _livre_de(caixa, lugares) and not sobre_titulo:
                    opcoes.append((lx, ly))
        for lugar_logo in opcoes:
            ocupado = base.copy()
            desenho = ImageDraw.Draw(ocupado)
            desenho.rectangle(encolher((titulo[0] - 20, titulo[1] - 20, titulo[2] + 20, titulo[3] + 20)), fill=255)
            if lugar_logo:
                lx, ly = lugar_logo
                desenho.rectangle(encolher((lx - 12, ly - 12, lx + LOGO_LARGURA + 12, ly + altura_logo + 12)), fill=255)
            encaixe = _maior_encaixe(silhueta, ocupado)
            # Só sai da posição preferida se a peça ganhar pelo menos 5% de área.
            if encaixe and (not melhor or encaixe[0] * encaixe[1] > melhor[3] * 1.05):
                melhor = (titulo, lugar_logo, tuple(v * GRADE for v in encaixe), encaixe[0] * encaixe[1])
    return melhor[:3]


def enquadrar(foto, cx, cy, zoom):
    """Quadrado da foto de perto: centro de 0 a 1 e quanto aproximar."""
    largura, altura = foto.size
    lado = min(largura, altura) / min(max(zoom, 1.0), 6.0)
    x = min(max(cx * largura, lado / 2), largura - lado / 2)
    y = min(max(cy * altura, lado / 2), altura - lado / 2)
    return (round(x - lado / 2), round(y - lado / 2), round(x + lado / 2), round(y + lado / 2))


def _lugares(pontos, lugares):
    """Escolhe o lugar de cada detalhe: o mais perto da marca, sem cruzar linhas."""
    return min(itertools.permutations(lugares),
               key=lambda ordem: sum(math.dist(p, l[:2]) for p, l in zip(pontos, ordem)))


def _linhas(desenho, c1, r1, c2, r2):
    """As duas linhas que encostam por fora nos dois círculos."""
    distancia = math.dist(c1, c2)
    if distancia <= abs(r2 - r1):
        return
    angulo = math.atan2(c2[1] - c1[1], c2[0] - c1[0])
    abertura = math.acos((r1 - r2) / distancia)
    for a in (angulo + abertura, angulo - abertura):
        desenho.line((c1[0] + r1 * math.cos(a), c1[1] + r1 * math.sin(a),
                      c2[0] + r2 * math.cos(a), c2[1] + r2 * math.sin(a)),
                     fill=VERMELHO, width=5 * ESCALA)


def montar(peca, marcas):
    """peca: foto principal (RGBA). marcas: até 4 dicionários com
    x, y, raio (de 0 a 1 na foto principal), foto, cx, cy e zoom."""
    marcas = marcas[:MAXIMO]
    lugares = LAYOUTS[len(marcas)]
    tela = Image.new("RGB", (imagem.TAMANHO * ESCALA,) * 2, imagem.BRANCO)

    caixa = imagem.caixa_util(peca)
    util = peca.crop(caixa)
    caixa_titulo, lugar_logo, posicao = planejar(util, lugares)
    w, h, px, py = (v * ESCALA for v in posicao)
    menor = util.resize((w, h), Image.LANCZOS)
    tela.paste(menor, (px, py), menor)
    escala = w / util.width

    desenho = ImageDraw.Draw(tela)
    pontos = [(px + (m["x"] * peca.width - caixa[0]) * escala,
               py + (m["y"] * peca.height - caixa[1]) * escala) for m in marcas]
    raios = [min(max(m["raio"] * peca.width * escala, 28 * ESCALA), 130 * ESCALA) for m in marcas]
    escolhidos = _lugares(pontos, [tuple(v * ESCALA for v in l) for l in lugares])

    for ponto, raio, (x, y, d) in zip(pontos, raios, escolhidos):
        _linhas(desenho, ponto, raio, (x, y), d / 2)
    for ponto, raio in zip(pontos, raios):
        desenho.ellipse((ponto[0] - raio, ponto[1] - raio, ponto[0] + raio, ponto[1] + raio),
                        outline=VERMELHO, width=5 * ESCALA)

    for marca, (x, y, d) in zip(marcas, escolhidos):
        foto = marca["foto"]
        perto = foto.crop(enquadrar(foto, marca["cx"], marca["cy"], marca["zoom"]))
        perto = ImageOps.fit(perto, (d, d), Image.LANCZOS)
        fundo = Image.new("RGBA", (d, d), (*imagem.BRANCO, 255))
        fundo.alpha_composite(perto)
        mascara = Image.new("L", (d, d), 0)
        ImageDraw.Draw(mascara).ellipse((0, 0, d - 1, d - 1), fill=255)
        canto = (x - d // 2, y - d // 2)
        tela.paste(fundo.convert("RGB"), canto, mascara)
        desenho.ellipse((*canto, canto[0] + d, canto[1] + d), outline=VERMELHO, width=8 * ESCALA)

    if lugar_logo:
        logo = _logo(ESCALA)
        tela.paste(logo, (lugar_logo[0] * ESCALA, lugar_logo[1] * ESCALA), logo)

    titulo = tuple(v * ESCALA for v in caixa_titulo)
    desenho.rectangle(titulo, fill=VERMELHO)
    desenho.text(((titulo[0] + titulo[2]) // 2, (titulo[1] + titulo[3]) // 2), "DETALHES",
                 font=imagem._fonte(108 * ESCALA, "Bold Condensed"), fill=(0, 0, 0), anchor="mm")
    return tela.resize((imagem.TAMANHO, imagem.TAMANHO), Image.LANCZOS)
