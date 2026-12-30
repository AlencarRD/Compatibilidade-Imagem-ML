"""Monta a imagem da aba Edição.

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
# O texto "DETALHES" é opcional. Ele vai para o lugar que deixa a peça maior;
# o primeiro da lista é o preferido. A logo fica sempre como nas compatibilidades.
TITULO = (500, 175)  # largura e altura da caixa
CANTOS_TITULO = [(40, 40), (300, 40), (660, 165), (660, 985), (350, 985), (40, 985)]
GRADE = 4  # o encaixe é calculado numa imagem 4 vezes menor, para ser rápido

# Para cada quantidade, os lugares (x, y, diâmetro) dos detalhes.
LAYOUTS = {
    0: [],
    1: [(600, 930, 480)],
    2: [(300, 945, 470), (900, 945, 470)],
    3: [(205, 200, 370), (205, 995, 370), (995, 995, 370)],
    4: [(205, 200, 370), (200, 1000, 360), (600, 1000, 360), (1000, 1000, 360)],
}


def _livre_de(retangulo, lugares, folga=12):
    """O retângulo está dentro da imagem e não encosta em nenhum círculo?"""
    x1, y1, x2, y2 = retangulo
    if x1 < 20 or y1 < 20 or x2 > imagem.TAMANHO - 20 or y2 > imagem.TAMANHO - 20:
        return False
    return all(math.dist((x, y), (min(max(x, x1), x2), min(max(y, y1), y2))) >= d / 2 + folga
               for x, y, d in lugares)


def _cruzam(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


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


def planejar(peca, lugares, texto=False):
    """Escolhe onde ficam o texto "DETALHES" (se houver) e a peça.

    Devolve (caixa do texto ou None, (largura, altura, x, y) da peça), em 1200 pontos.
    """
    logo, lugar = imagem.logo()
    caixa_logo = (*lugar, lugar[0] + logo.width, lugar[1] + logo.height) if logo else None
    lado = imagem.TAMANHO // GRADE
    silhueta = peca.getchannel("A").point(lambda v: 255 if v > 18 else 0)
    silhueta.thumbnail((600, 600))
    encolher = lambda r: [round(v / GRADE) for v in r]
    com_folga = lambda r, f: (r[0] - f, r[1] - f, r[2] + f, r[3] + f)

    base = Image.new("L", (lado, lado), 255)  # 255 = a peça não pode entrar aqui
    desenho = ImageDraw.Draw(base)
    desenho.rectangle(encolher((30, 30, 1170, 1170)), fill=0)
    if caixa_logo:
        desenho.rectangle(encolher(com_folga(caixa_logo, 12)), fill=255)
    for x, y, d in lugares:
        raio = d / 2 + 30
        desenho.ellipse(encolher((x - raio, y - raio, x + raio, y + raio)), fill=255)

    melhor = None
    for canto in CANTOS_TITULO if texto else [None]:
        titulo, ocupado = None, base
        if canto:
            titulo = (*canto, canto[0] + TITULO[0], canto[1] + TITULO[1])
            if not _livre_de(titulo, lugares) or caixa_logo and _cruzam(titulo, caixa_logo):
                continue
            ocupado = base.copy()
            ImageDraw.Draw(ocupado).rectangle(encolher(com_folga(titulo, 20)), fill=255)
        encaixe = _maior_encaixe(silhueta, ocupado)
        # Só sai do lugar preferido se a peça ganhar pelo menos 5% de área.
        if encaixe and (not melhor or encaixe[0] * encaixe[1] > melhor[2] * 1.05):
            melhor = (titulo, tuple(v * GRADE for v in encaixe), encaixe[0] * encaixe[1])
    return melhor[:2]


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


def ponto_na_foto(peca, x, y, quantas, texto=False):
    """Converte um ponto da imagem pronta em ponto da foto (None se for fora da peça)."""
    caixa = imagem.caixa_util(peca)
    _, (w, h, px, py) = planejar(peca.crop(caixa), LAYOUTS[quantas], texto)
    if not (px <= x < px + w and py <= y < py + h):
        return None
    return (int(caixa[0] + (x - px) * (caixa[2] - caixa[0]) / w),
            int(caixa[1] + (y - py) * (caixa[3] - caixa[1]) / h))


def montar(peca, marcas, texto=False):
    """peca: foto principal (RGBA). marcas: até 4 dicionários com
    x, y, raio (de 0 a 1 na foto principal), foto, cx, cy e zoom.
    texto: escreve "DETALHES" na imagem."""
    marcas = marcas[:MAXIMO]
    lugares = LAYOUTS[len(marcas)]
    tela = Image.new("RGB", (imagem.TAMANHO * ESCALA,) * 2, imagem.BRANCO)

    caixa = imagem.caixa_util(peca)
    util = peca.crop(caixa)
    caixa_titulo, posicao = planejar(util, lugares, texto)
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

    logo, lugar = imagem.logo(ESCALA)
    if logo:
        tela.paste(logo, lugar, logo)

    if caixa_titulo:
        titulo = tuple(v * ESCALA for v in caixa_titulo)
        desenho.rectangle(titulo, fill=VERMELHO)
        desenho.text(((titulo[0] + titulo[2]) // 2, (titulo[1] + titulo[3]) // 2), "DETALHES",
                     font=imagem._fonte(108 * ESCALA, "Bold Condensed"), fill=(0, 0, 0), anchor="mm")
    return tela.resize((imagem.TAMANHO, imagem.TAMANHO), Image.LANCZOS)
