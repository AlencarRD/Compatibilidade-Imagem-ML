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


def _achar_veiculos(texto, veiculos):
    achados = []
    for apelido, marca, modelo in veiculos:
        padrao = rf"(?<![\w-]){re.escape(apelido)}(?![\w-])(\s+g[1-8](?!\w))?"
        for m in list(re.finditer(padrao, texto)):
            geracao = f" {m.group(1).strip().upper()}" if m.group(1) else ""
            achados.append((m.start(), "veiculo", (marca, modelo + geracao)))
            texto = _apagar(texto, m.start(), m.end())
    return achados, texto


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
        for marca, modelo in lista:
            linha = f"{marca} - {modelo}"
            if periodos:
                linha += " " + " / ".join(periodos)
            if linha not in linhas:
                linhas.append(linha)
    return linhas
