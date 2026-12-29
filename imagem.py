"""Monta a imagem: foto em cima, faixa COMPATIBILIDADE e a lista embaixo."""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

TAMANHO = 1200
VERMELHO = (241, 79, 72)
AZUL = (11, 135, 254)
PRETO = (0, 0, 0)

AREA_FOTO = (30, 30, 1170, 595)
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


def abrir_foto(caminho):
    """Abre a foto, endireita fotos de celular e tira fundo transparente."""
    foto = ImageOps.exif_transpose(Image.open(caminho)).convert("RGBA")
    fundo = Image.new("RGBA", foto.size, "white")
    return Image.alpha_composite(fundo, foto).convert("RGB")


def cortar_bordas_brancas(foto, margem=15):
    """Se o fundo já é branco, corta a sobra para a peça aparecer maior."""
    largura, altura = foto.size
    cantos = [(0, 0), (largura - 1, 0), (0, altura - 1), (largura - 1, altura - 1)]
    if any(min(foto.getpixel(c)) < 240 for c in cantos):
        return foto
    diferenca = ImageChops.difference(foto, Image.new("RGB", foto.size, "white"))
    caixa = diferenca.convert("L").point(lambda v: 255 if v > 18 else 0).getbbox()
    if not caixa:
        return foto
    return foto.crop((
        max(caixa[0] - margem, 0), max(caixa[1] - margem, 0),
        min(caixa[2] + margem, largura), min(caixa[3] + margem, altura),
    ))


def _quebrar(texto, fonte, largura):
    partes = []
    for palavra in texto.split():
        tentativa = f"{partes[-1]} {palavra}" if partes else palavra
        if partes and fonte.getlength(tentativa) <= largura:
            partes[-1] = tentativa
        else:
            partes.append(palavra)
    return partes


def _ajustar_lista(linhas, largura, altura):
    """Acha a maior letra em que toda a lista cabe na faixa azul."""
    for tamanho in range(66, 21, -2):
        fonte = _fonte(tamanho)
        blocos = [_quebrar(linha.upper(), fonte, largura) for linha in linhas]
        passo, espaco = int(tamanho * 1.1), int(tamanho * 0.45)
        total = sum(len(b) for b in blocos) * passo + espaco * (len(blocos) - 1)
        cabe_largura = all(fonte.getlength(p) <= largura for b in blocos for p in b)
        if total <= altura and cabe_largura:
            return fonte, blocos, passo, espaco, total
    raise ValueError("A lista é grande demais para caber na imagem.")


def montar(foto, linhas):
    """Recebe a foto (já aberta) e as linhas; devolve a imagem pronta."""
    tela = Image.new("RGB", (TAMANHO, TAMANHO), "white")

    x1, y1, x2, y2 = AREA_FOTO
    peca = ImageOps.contain(cortar_bordas_brancas(foto), (x2 - x1, y2 - y1),
                            Image.LANCZOS)
    tela.paste(peca, (x1 + (x2 - x1 - peca.width) // 2,
                      y1 + (y2 - y1 - peca.height) // 2))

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
        fonte, blocos, passo, espaco, total = _ajustar_lista(
            linhas, TAMANHO - 100, altura)
        y = (FAIXA_LISTA[1] + FAIXA_LISTA[3] - total) // 2
        for bloco in blocos:
            for parte in bloco:
                desenho.text((TAMANHO // 2, y + passo // 2), parte, font=fonte,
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
