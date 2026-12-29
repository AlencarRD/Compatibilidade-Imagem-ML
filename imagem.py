"""Monta a imagem: foto em cima, faixa COMPATIBILIDADE e a lista embaixo."""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

TAMANHO = 1200
VERMELHO = (241, 79, 72)
AZUL = (11, 135, 254)
PRETO = (0, 0, 0)

AREA_FOTO = (30, 30, 1170, 595)
AREA_FOTO_COM_LOGO = (60, 185, 1170, 600)  # deixa o logo livre no topo

# Toda imagem colocada na pasta "fundos" aparece como opção no programa.
PASTA_FUNDOS = Path(__file__).with_name("fundos")
FAIXA_TITULO = (0, 618, TAMANHO, 786)
FAIXA_LISTA = (0, 813, TAMANHO, 1163)

# Se você colocar um arquivo "fonte.ttf" na pasta do programa, ele é usado.
FONTES = [
    Path(__file__).with_name("fonte.ttf"),
    Path("C:/Windows/Fonts/ariblk.ttf"),
    Path("C:/Windows/Fonts/arialbd.ttf"),
]


def _fonte(tamanho):
    for caminho in FONTES:
        if caminho.exists():
            return ImageFont.truetype(str(caminho), tamanho)
    return ImageFont.load_default(tamanho)


def listar_fundos():
    """Devolve {nome: caminho} das imagens da pasta "fundos"."""
    if not PASTA_FUNDOS.is_dir():
        return {}
    return {c.stem: c for c in sorted(PASTA_FUNDOS.iterdir())
            if c.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")}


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


def _encaixe(foto, fundo):
    """Devolve (recorte da foto, x, y, largura, altura) de onde a peça é desenhada."""
    com_logo = fundo and "com logo" in Path(fundo).stem.lower()
    x1, y1, x2, y2 = AREA_FOTO_COM_LOGO if com_logo else AREA_FOTO
    caixa = caixa_util(foto)
    largura, altura = caixa[2] - caixa[0], caixa[3] - caixa[1]
    escala = min((x2 - x1) / largura, (y2 - y1) / altura)
    w, h = max(round(largura * escala), 1), max(round(altura * escala), 1)
    return caixa, x1 + (x2 - x1 - w) // 2, y1 + (y2 - y1 - h) // 2, w, h


def ponto_na_foto(foto, fundo, x, y):
    """Converte um ponto da imagem pronta em ponto da foto (None se for fora)."""
    caixa, px, py, w, h = _encaixe(foto, fundo)
    if not (px <= x < px + w and py <= y < py + h):
        return None
    return (int(caixa[0] + (x - px) * (caixa[2] - caixa[0]) / w),
            int(caixa[1] + (y - py) * (caixa[3] - caixa[1]) / h))


def _quebrar(texto, fonte, largura):
    partes = []
    for palavra in texto.split():
        tentativa = f"{partes[-1]} {palavra}" if partes else palavra
        if partes and fonte.getlength(tentativa) <= largura:
            partes[-1] = tentativa
        else:
            partes.append(palavra)
    return partes


def _ajustar_coluna(linhas, largura, altura, minimo, maximo=66):
    """Maior letra em que as linhas cabem em uma coluna (ou None)."""
    for tamanho in range(maximo, minimo - 1, -2):
        fonte = _fonte(tamanho)
        blocos = [_quebrar(linha.upper(), fonte, largura) for linha in linhas]
        passo, espaco = int(tamanho * 1.1), int(tamanho * 0.45)
        total = sum(len(b) for b in blocos) * passo + espaco * (len(blocos) - 1)
        cabe_largura = all(fonte.getlength(p) <= largura for b in blocos for p in b)
        if total <= altura and cabe_largura:
            return tamanho, blocos, passo, espaco, total
    return None


def _ajustar_lista(linhas, altura):
    """Devolve as colunas: uma só, ou duas se a letra ficaria pequena demais."""
    uma = _ajustar_coluna(linhas, TAMANHO - 100, altura, 22)
    if uma and uma[0] >= 34:
        return [(TAMANHO // 2, uma)]
    melhor = None
    # Procura onde dividir para as duas colunas ficarem com a maior letra.
    for corte in range(1, len(linhas)):
        if " - " not in linhas[corte] and " - " in linhas[corte - 1]:
            continue  # não separa o motor do seu veículo
        a = _ajustar_coluna(linhas[:corte], TAMANHO // 2 - 50, altura, 18)
        b = _ajustar_coluna(linhas[corte:], TAMANHO // 2 - 50, altura, 18)
        if a and b and (not melhor or min(a[0], b[0]) > melhor[0]):
            # As duas colunas usam a mesma letra.
            letra = min(a[0], b[0])
            a = _ajustar_coluna(linhas[:corte], TAMANHO // 2 - 50, altura, 18, letra)
            b = _ajustar_coluna(linhas[corte:], TAMANHO // 2 - 50, altura, 18, letra)
            melhor = (letra, [(TAMANHO // 4 + 5, a), (TAMANHO * 3 // 4 - 5, b)])
    if melhor and (not uma or melhor[0] > uma[0]):
        return melhor[1]
    if uma:
        return [(TAMANHO // 2, uma)]
    raise ValueError("A lista é grande demais para caber na imagem.")


def montar(foto, linhas, fundo=None):
    """Recebe a foto (já aberta), as linhas e o fundo; devolve a imagem pronta."""
    if fundo:
        tela = ImageOps.fit(Image.open(fundo).convert("RGB"), (TAMANHO, TAMANHO),
                            Image.LANCZOS)
    else:
        tela = Image.new("RGB", (TAMANHO, TAMANHO), "white")

    caixa, x, y, w, h = _encaixe(foto, fundo)
    peca = foto.crop(caixa).resize((w, h), Image.LANCZOS)
    tela.paste(peca, (x, y), peca)

    desenho = ImageDraw.Draw(tela)
    desenho.rectangle(FAIXA_TITULO, fill=VERMELHO)
    desenho.rectangle(FAIXA_LISTA, fill=AZUL)

    titulo = "COMPATIBILIDADE"
    tamanho = 110
    while _fonte(tamanho).getlength(titulo) > TAMANHO - 130:
        tamanho -= 2
    centro_titulo = (FAIXA_TITULO[1] + FAIXA_TITULO[3]) // 2
    desenho.text((TAMANHO // 2, centro_titulo), titulo, font=_fonte(tamanho),
                 fill=PRETO, anchor="mm")

    if linhas:
        altura = FAIXA_LISTA[3] - FAIXA_LISTA[1] - 40
        for centro, (tamanho, blocos, passo, espaco, total) in _ajustar_lista(linhas, altura):
            fonte = _fonte(tamanho)
            y = (FAIXA_LISTA[1] + FAIXA_LISTA[3] - total) // 2
            for bloco in blocos:
                for parte in bloco:
                    desenho.text((centro, y + passo // 2), parte, font=fonte,
                                 fill=PRETO, anchor="mm")
                    y += passo
                y += espaco
    return tela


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
