"""Lê o título do anúncio e devolve as linhas de compatibilidade.

Não usa inteligência artificial: só entra na lista o veículo que está escrito
no título. Os veículos conhecidos ficam no arquivo veiculos.csv.
"""
import csv
import re
import unicodedata
from pathlib import Path

ARQUIVO_VEICULOS = Path(__file__).with_name("veiculos.csv")

ANO = r"(?:19[6-9]\d|20[0-3]\d|\d{2})"
ANO4 = r"(?:19[6-9]\d|20[0-3]\d)"
FAIXA = re.compile(
    rf"(?<![\w.,])({ANO})\s*(?:/|-|_|\ba\b|\bate\b)\s*({ANO})(?!\w|[.,]\d)"
)
EM_DIANTE = re.compile(rf"(?<![\w.,])({ANO})\s*(?:em diante\b|\+)")
ATE = re.compile(rf"\bate\s+({ANO})(?!\w|[.,]\d)")
ANO_SOLTO = re.compile(rf"(?<![\w.,/-])({ANO4})(?!\w|[.,]\d)")


# Nomes que também podem ser código, medida ou palavra comum. Sozinhos, pedem
# conferência; se o título já tem um carro de nome claro, são ignorados. Com a
# marca ao lado ("Audi A4", "GM D20") valem como qualquer outro.
AMBIGUOS = frozenset("""
a1 a3 a4 a5 a6 a7 q3 q5 rs4 s3 s4 tt x1 x3 x5 z3 xe xf qq j2 j3 c5 a10 a20 a-20
c10 c-10 c20 c-20 d20 d-20 eos zoe rcz a160 a190 c180 c200 c250 c280 c300 300c
118i 120i 318i 320i 320d 325i 328i 335i 520i panorama variant topic daily edge
puma dart soul nitro suprema premio
""".split())
APELIDOS_DE_MARCA = {"chevrolet": ["gm"], "volkswagen": ["vw"],
                     "mercedes-benz": ["mercedes"]}


# Grafias juntas que viram palavra comum (nome de peça) não são criadas.
PALAVRAS_COMUNS = frozenset({"escudo"})
# Família em que a geração (G5, G6...) escrita em um carro vale para os outros
# do mesmo título, com as gerações que cada um teve.
FAMILIA_G = {"Gol": range(1, 9), "Saveiro": range(1, 9),
             "Voyage": (1, 2, 3, 5, 6, 7, 8), "Parati": range(1, 5)}
COM_GERACAO = re.compile(r"(.+) G([1-8])")


def _grafias(apelido):
    """O mesmo nome junto, separado ou com hífen ("santa fe" e "santafe").

    Só quando cada parte tem 2 letras ou mais: separar "a-20" ou "e-scudo"
    criaria trechos que aparecem em qualquer título.
    """
    partes = re.split(r"[ -]", apelido)
    if len(partes) < 2 or min(map(len, partes)) < 2:
        return []
    return [g for g in (sep.join(partes) for sep in ("", " ", "-"))
            if g != apelido and g not in PALAVRAS_COMUNS]


def normalizar(texto):
    """Minúsculas e sem acentos, para comparar sem errar por digitação."""
    decomposto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def carregar_veiculos(caminho=ARQUIVO_VEICULOS):
    """Devolve [(apelido, marca, modelo)], dos apelidos maiores para os menores."""
    veiculos = []
    with open(caminho, encoding="utf-8-sig", newline="") as arquivo:
        linhas = csv.reader(arquivo, delimiter=";")
        next(linhas, None)
        for linha in linhas:
            if len(linha) < 3:
                continue
            marca, modelo, apelidos = (campo.strip() for campo in linha[:3])
            for apelido in apelidos.split("|"):
                apelido = normalizar(apelido.strip())
                if apelido:
                    veiculos.append((apelido, marca, modelo))
    escritos = {apelido for apelido, _, _ in veiculos}
    for apelido, marca, modelo in list(veiculos):
        for grafia in _grafias(apelido):
            if grafia not in escritos:  # o que está no arquivo tem prioridade
                escritos.add(grafia)
                veiculos.append((grafia, marca, modelo))
    veiculos.sort(key=lambda v: len(v[0]), reverse=True)
    return veiculos


def _ano_completo(texto):
    ano = int(texto)
    if ano >= 100:
        return ano
    if ano >= 60:
        return 1900 + ano
    return 2000 + ano if ano <= 35 else None


def _apagar(texto, inicio, fim):
    return texto[:inicio] + " " * (fim - inicio) + texto[fim:]


def _marca_ao_lado(antes, depois, marca):
    nomes = [normalizar(marca), *APELIDOS_DE_MARCA.get(normalizar(marca), [])]
    padrao = "|".join(map(re.escape, nomes))
    return bool(re.search(rf"\b(?:{padrao})\s*[-:]?\s*$", antes)
                or re.match(rf"\s*(?:{padrao})\b", depois))


def _casar(texto, veiculos):
    """Devolve ([(posição, apelido, marca, modelo, em dúvida)], texto sem eles)."""
    original, achados = texto, []
    for apelido, marca, modelo in veiculos:
        padrao = rf"(?<![\w-]){re.escape(apelido)}(?![\w-])(\s+g[1-8](?!\w))?"
        for m in list(re.finditer(padrao, texto)):
            geracao = f" {m.group(1).strip().upper()}" if m.group(1) else ""
            duvida = apelido in AMBIGUOS and not _marca_ao_lado(
                original[:m.start()], original[m.end():], marca)
            achados.append((m.start(), apelido, marca, modelo + geracao, duvida))
            texto = _apagar(texto, m.start(), m.end())
    return achados, texto


def _achar_veiculos(texto, veiculos):
    achados, texto = _casar(texto, veiculos)
    ha_claro = any(not a[4] for a in achados)
    return [(posicao, "veiculo", (marca, modelo))
            for posicao, _, marca, modelo, duvida in achados
            if not (duvida and ha_claro)], texto


def duvidas(anuncio, veiculos=None):
    """Avisos sobre os nomes curtos do título."""
    veiculos = veiculos if veiculos is not None else carregar_veiculos()
    achados, _ = _casar(normalizar(anuncio), veiculos)
    ha_claro = any(not a[4] for a in achados)
    return [f'Ignorei "{apelido.upper()}" ({marca} {modelo}): há outro carro no título.'
            if ha_claro else
            f'Confira: li "{apelido.upper()}" como {marca} {modelo}.'
            for _, apelido, marca, modelo, duvida in sorted(achados) if duvida]


def _achar_anos(texto):
    achados = []
    for m in list(FAIXA.finditer(texto)):
        de, ate = _ano_completo(m.group(1)), _ano_completo(m.group(2))
        if de and ate and de <= ate:
            periodo = str(de) if de == ate else f"{de} a {ate}"
            achados.append((m.start(), "ano", periodo))
            texto = _apagar(texto, m.start(), m.end())

    for padrao, modelo in ((EM_DIANTE, "{} em diante"), (ATE, "até {}")):
        for m in list(padrao.finditer(texto)):
            ano = _ano_completo(m.group(1))
            if ano:
                achados.append((m.start(), "ano", modelo.format(ano)))
                texto = _apagar(texto, m.start(), m.end())

    # Anos escritos um a um (2008 2009 2010) viram uma faixa só.
    grupos = []
    for m in ANO_SOLTO.finditer(texto):
        ano = int(m.group(1))
        junto = grupos and not texto[grupos[-1]["fim"]:m.start()].strip(" ,e")
        if junto and ano == grupos[-1]["ate"] + 1:
            grupos[-1].update(ate=ano, fim=m.end())
        else:
            grupos.append({"pos": m.start(), "de": ano, "ate": ano, "fim": m.end()})
    for g in grupos:
        periodo = str(g["de"]) if g["de"] == g["ate"] else f"{g['de']} a {g['ate']}"
        achados.append((g["pos"], "ano", periodo))
    return achados


def _espalhar_geracao(carros):
    """Dá a geração aos carros da família que foram escritos sem ela."""
    escritas = set()
    for marca, modelo in carros:
        m = COM_GERACAO.fullmatch(modelo)
        if m and marca == "Volkswagen" and m.group(1) in FAMILIA_G:
            escritas.add(int(m.group(2)))
    if len(escritas) != 1:  # duas gerações diferentes: não dá para adivinhar
        return carros
    g = escritas.pop()
    return [(marca, f"{modelo} G{g}")
            if marca == "Volkswagen" and g in FAMILIA_G.get(modelo, ()) else (marca, modelo)
            for marca, modelo in carros]


def extrair(titulo, veiculos=None):
    """Devolve uma lista como ["Fiat - Fiorino 2017 a 2021", ...]."""
    veiculos = veiculos if veiculos is not None else carregar_veiculos()
    texto = normalizar(titulo)
    achados, resto = _achar_veiculos(texto, veiculos)
    achados += _achar_anos(resto)

    # Cada ano vale para os veículos escritos antes dele.
    grupos = []  # [(veículos, períodos)]
    for _, tipo, valor in sorted(achados, key=lambda a: a[0]):
        if tipo == "veiculo":
            if not grupos or grupos[-1][1]:
                grupos.append(([], []))
            grupos[-1][0].append(valor)
        elif grupos:
            grupos[-1][1].append(valor)

    # Veículo sem ano no fim do título usa o último ano informado.
    if len(grupos) > 1 and not grupos[-1][1]:
        grupos[-1][1].extend(grupos[-2][1])

    linhas = []
    for lista, periodos in grupos:
        for marca, modelo in _espalhar_geracao(lista):
            linha = f"{marca} - {modelo}"
            if periodos:
                linha += " " + " / ".join(periodos)
            if linha not in linhas:
                linhas.append(linha)
    return linhas
