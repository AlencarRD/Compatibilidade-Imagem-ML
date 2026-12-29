"""Cuida do banco de carros (veiculos.csv): aprende, confere e salva."""
import re
import shutil

import titulo

CABECALHO = "marca;modelo;como aparece no título (separe com |)"

# "Marca - Modelo, Outro Modelo 2018 a 2025"
LINHA_DE_CARRO = re.compile(r"^\s*([^|;,]+?)\s+-\s+([^|;]+?)\s*$")
INICIO_DOS_ANOS = re.compile(r"\s+(?:(?:19|20)\d\d\b|até\b).*$")
GERACAO = re.compile(r"\s+G[1-8]$", re.IGNORECASE)


def carros_das_linhas(linhas):
    """Tira [(marca, modelo)] das linhas que vão para a imagem."""
    carros = []
    for linha in linhas:
        m = LINHA_DE_CARRO.match(linha)
        if not m:
            continue
        marca = m.group(1)
        for modelo in INICIO_DOS_ANOS.sub("", m.group(2)).split(","):
            modelo = GERACAO.sub("", modelo.strip())
            if modelo and len(marca) <= 25 and len(modelo) <= 30:
                carros.append((marca, modelo))
    return carros


def aprender(linhas, caminho=titulo.ARQUIVO_VEICULOS):
    """Acrescenta ao banco os carros que ainda não estão nele e os devolve."""
    conhecidos = titulo.carregar_veiculos(caminho)
    apelidos = {apelido for apelido, _, _ in conhecidos}
    pares = {(titulo.normalizar(ma), titulo.normalizar(mo)) for _, ma, mo in conhecidos}
    novos, acrescentar = [], []
    for marca, modelo in carros_das_linhas(linhas):
        chave = (titulo.normalizar(marca), titulo.normalizar(modelo))
        # Modelo que é só número (500, 2008) se confunde com ano: exige a marca.
        apelido = " ".join(chave) if chave[1].isdigit() else chave[1]
        if chave in pares or apelido in apelidos:
            continue
        pares.add(chave)
        apelidos.add(apelido)
        novos.append(f"{marca} - {modelo}")
        acrescentar.append(f"{marca};{modelo};{apelido}")
    if acrescentar:
        texto = caminho.read_text(encoding="utf-8-sig").rstrip("\n")
        caminho.write_text(texto + "\n" + "\n".join(acrescentar) + "\n", encoding="utf-8")
    return novos


NAO_RECONHECIDOS = titulo.ARQUIVO_VEICULOS.with_name("titulos_nao_reconhecidos.txt")


def anotar_nao_reconhecido(anuncio, caminho=None):
    """Guarda o título em que nenhum carro foi reconhecido, sem repetir."""
    caminho = caminho or NAO_RECONHECIDOS
    anuncio = " ".join(anuncio.split())[:120]
    if not anuncio or titulo.extrair(anuncio):
        return
    ja = caminho.read_text(encoding="utf-8").splitlines() if caminho.exists() else []
    if anuncio not in ja:
        with caminho.open("a", encoding="utf-8") as arquivo:
            arquivo.write(anuncio + "\n")


def conferir(texto):
    """Limpa um texto colado (de uma IA, por exemplo). Devolve (texto, erros)."""
    linhas, erros = [], []
    for numero, linha in enumerate(texto.splitlines(), 1):
        linha = linha.strip()
        if not linha or linha.startswith("```") or linha.lower().startswith("marca;"):
            continue
        campos = [c.strip() for c in linha.split(";")]
        if len(campos) != 3 or not all(campos):
            erros.append(f"linha {numero}: {linha[:50]}")
            continue
        linhas.append(";".join(campos))
    if not linhas and not erros:
        erros.append("a lista está vazia")
    return "\n".join([CABECALHO, *linhas]) + "\n", erros


def salvar(texto, caminho=titulo.ARQUIVO_VEICULOS):
    """Grava o banco, guardando antes uma cópia do que existia."""
    if caminho.exists():
        shutil.copyfile(caminho, caminho.with_name("veiculos_anterior.csv"))
    caminho.write_text(texto, encoding="utf-8")


def pedido_para_ia(texto):
    """Texto pronto para colar em uma IA."""
    return (
        "Abaixo está o banco de carros do meu programa de autopeças (mercado brasileiro).\n"
        "Cada linha é: marca;modelo;como aparece no título do anúncio (várias formas "
        "separadas por |, em minúsculas e sem acento).\n"
        "Revise: corrija marcas e nomes errados, junte repetidos e acrescente formas de "
        "escrever que faltam. Não use ponto e vírgula dentro dos nomes.\n"
        "Responda SOMENTE com a lista completa, no mesmo formato, sem explicações.\n\n"
        + texto.strip() + "\n")
