"""Confere as linhas de compatibilidade com os carros da tabela FIPE.

Diz se o carro existiu naquele ano, com aquele motor e combustível. Não diz se
a peça serve nele. Marcas que ainda não foram baixadas por inteiro (veja
carros_fipe_completas.txt) não são conferidas, para não dar aviso falso.
"""
import csv
import re
from functools import lru_cache
from pathlib import Path

import titulo

PASTA = Path(__file__).parent
ARQUIVO_CARROS = PASTA / "carros_fipe.csv"
ARQUIVO_COMPLETAS = PASTA / "carros_fipe_completas.txt"

CILINDRADA = re.compile(r"(?<![\d.])[0-6]\.\d(?![\d.])")
# Nomes que a FIPE escreveu de mais de um jeito.
OUTROS_NOMES = {"oroch": ["duster oroch"]}
COMBUSTIVEIS = {  # o que está na linha -> o que vale na FIPE
    "flex": {"flex"},
    "diesel": {"diesel"},
    "gasolina": {"gasolina", "flex"},
    "etanol": {"alcool", "flex"},
    "alcool": {"alcool", "flex"},
}


def _palavras(texto):
    return " ".join(re.findall(r"[a-z0-9.]+", titulo.normalizar(texto)))


@lru_cache(maxsize=1)
def carregar_base():
    """Devolve {marca: [(versão, ano, combustível)]} só das marcas completas."""
    if not ARQUIVO_CARROS.exists() or not ARQUIVO_COMPLETAS.exists():
        return {}
    completas = {titulo.normalizar(m.strip())
                 for m in ARQUIVO_COMPLETAS.read_text(encoding="utf-8").splitlines()}
    base = {}
    with ARQUIVO_CARROS.open(encoding="utf-8-sig", newline="") as arquivo:
        for linha in csv.DictReader(arquivo, delimiter=";"):
            marca = titulo.normalizar(linha["marca"])
            if marca in completas:
                base.setdefault(marca, []).append(
                    (f" {_palavras(linha['versao'])} ", int(linha["ano"]),
                     titulo.normalizar(linha["combustivel"])))
    return base


def _versoes(carros, modelo):
    """Versões do modelo: primeiro as que começam com o nome, senão as que o contêm."""
    nome = _palavras(re.sub(r"\s+G[1-8]$", "", modelo))
    if not nome:
        return []
    inicios = tuple(f" {n} " for n in [nome, *OUTROS_NOMES.get(nome, [])])
    return ([c for c in carros if c[0].startswith(inicios)]
            or [c for c in carros if f" {nome} " in c[0]])


def _escrever(anos):
    faixas = []
    for ano in sorted(anos):
        if faixas and ano == faixas[-1][1] + 1:
            faixas[-1][1] = ano
        else:
            faixas.append([ano, ano])
    return " / ".join(str(a) if a == b else f"{a} a {b}" for a, b in faixas)


def _separar(linha):
    """"Fiat - Toro 2015 a 2020" -> ("Fiat", ["Toro"], ["2015 a 2020"], motor)."""
    marca, resto = linha.split(" - ", 1)
    normal = titulo.normalizar(resto)
    motor = " ".join(CILINDRADA.findall(normal)
                     + [c for c in COMBUSTIVEIS if re.search(rf"\b{c}\b", normal)])
    achados = sorted(titulo._achar_anos(normal))
    nomes = resto[:achados[0][0]] if achados else resto
    nomes = CILINDRADA.sub(" ", nomes)
    nomes = re.sub(rf"(?i)\b({'|'.join(COMBUSTIVEIS)}|turbo|4x2|4x4|16v|8v)\b", " ", nomes)
    modelos = [" ".join(n.split()) for n in nomes.split(",") if n.strip()]
    return marca.strip(), modelos, [a[2] for a in achados], motor


def _anos_do_periodo(periodo, existentes):
    """Devolve (anos que existem, anos que não existem, texto corrigido)."""
    numeros = [int(n) for n in re.findall(r"\d{4}", periodo)]
    if "diante" in periodo:
        primeiro = min(existentes)
        if numeros[0] >= primeiro:
            return {a for a in existentes if a >= numeros[0]}, [], periodo
        return set(existentes), [numeros[0]], f"{primeiro} em diante"
    if periodo.startswith("ate"):
        limite = {a for a in existentes if a <= numeros[0]}
        return limite, [] if limite else [numeros[0]], f"até {numeros[0]}" if limite else ""
    pedidos = set(range(numeros[0], numeros[-1] + 1))
    return pedidos & existentes, sorted(pedidos - existentes), _escrever(pedidos & existentes)


def _tem_motor(versoes, motor):
    cilindradas = CILINDRADA.findall(motor)
    combustiveis = [c for c in COMBUSTIVEIS if re.search(rf"\b{c}\b", motor)]
    if not cilindradas and not combustiveis:
        return True
    return any(
        (not cilindradas or any(f" {c} " in v[0] for c in cilindradas))
        and (not combustiveis or any(v[2] in COMBUSTIVEIS[c] for c in combustiveis))
        for v in versoes)


def conferir(linhas, base=None):
    """Devolve (avisos, linhas corrigidas, marcas que não foram conferidas)."""
    base = carregar_base() if base is None else base
    avisos, corrigidas, sem_base = [], [], []
    versoes_da_linha = []  # versões do carro da linha de cima, para conferir o motor
    nome_da_linha = ""

    for linha in linhas:
        if " - " not in linha:  # linha de motor: "2.0 Flex 4x2 | 2.0 Diesel 4x4"
            partes = []
            for parte in linha.split(" | "):
                if (not versoes_da_linha
                        or _tem_motor(versoes_da_linha, titulo.normalizar(parte))):
                    partes.append(parte)
                else:
                    avisos.append(f"{nome_da_linha}: a FIPE não tem \"{parte}\".")
            if partes:
                corrigidas.append(" | ".join(partes))
            continue

        marca, modelos, periodos, motor = _separar(linha)
        versoes_da_linha, nome_da_linha = [], f"{marca} {', '.join(modelos)}"
        carros = base.get(titulo.normalizar(marca))
        if carros is None:
            if marca not in sem_base:
                sem_base.append(marca)
            corrigidas.append(linha)
            continue

        grupos = {}  # anos corrigidos -> modelos
        mudou = False
        for modelo in modelos:
            versoes = _versoes(carros, modelo)
            if not versoes:
                avisos.append(f"{marca} {modelo}: modelo não encontrado na FIPE.")
                grupos.setdefault(" / ".join(periodos), []).append(modelo)
                continue
            existentes = {v[1] for v in versoes}
            validos, faltam, textos = set(), [], []
            for periodo in periodos:
                anos, fora, texto = _anos_do_periodo(periodo, existentes)
                validos |= anos
                faltam += fora
                textos.append(texto)
            if faltam:
                mudou = True
                avisos.append(f"{marca} {modelo}: não existe em {_escrever(faltam)} "
                              f"(na FIPE: {_escrever(existentes)}).")
            do_periodo = [v for v in versoes if v[1] in validos] if validos else versoes
            versoes_da_linha += do_periodo
            if motor and not _tem_motor(do_periodo, motor):
                avisos.append(f"{marca} {modelo}: a FIPE não tem o motor \"{motor}\" "
                              "nesses anos.")
            grupos.setdefault(" / ".join(t for t in textos if t), []).append(modelo)

        if not mudou:
            corrigidas.append(linha)
            continue
        for anos, nomes in grupos.items():
            # Sem nenhum ano válido não há o que sugerir: a linha fica como está.
            corrigidas.append(f"{marca} - {', '.join(nomes)} {anos}" if anos else linha)

    return avisos, corrigidas, sem_base
