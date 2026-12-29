"""Confere as linhas de compatibilidade com os carros da tabela FIPE.

Diz se o carro existiu naquele ano, com aquele motor, combustível, tração,
câmbio, válvulas e versão. Não diz se a peça serve nele. Marcas que ainda não foram baixadas por inteiro (veja
carros_fipe_completas.txt) não são conferidas, para não dar aviso falso.
"""
import csv
import re
from functools import lru_cache
from pathlib import Path

import lista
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
# Nomes de versão que o anúncio pode citar.
VERSOES = (
    "adventure", "altitude", "attractive", "audace", "blackhawk", "blackjack",
    "comfortline", "endurance", "essence", "freedom", "highline", "hurricane",
    "iconic", "impetus", "intense", "limited", "longitude", "moab", "outsider",
    "overland", "ranch", "rubicon", "sahara", "sport", "sporting", "sportline",
    "stepway", "trailhawk", "trekking", "trendline", "ultra", "volcano", "zen")
TURBO = {"turbo", "tb", "tsi", "tdi", "t200", "t270", "thp", "tgdi"}
TRACAO_4X4 = {"4x4", "4wd", "awd", "4motion"}
# "Automático" e "manual" costumam descrever a peça (vidro manual). Só valem como
# câmbio quando escritos junto de "câmbio", "marchas" ou do motor.
CAMBIO = [r"\bcambio\s+(automatico|automatica|manual|mecanico)\b",
          r"\b(automatico|automatica|manual|mecanico)\s+(?:de\s+)?\d+\s*marchas\b",
          r"(?<![\d.])[0-6]\.\d[^,;|]{0,25}?\b(automatico|automatica|manual|mecanico|aut|mec)\b"]
# Palavras que não fazem parte do nome do modelo na linha da imagem.
FORA_DO_NOME = "|".join([*VERSOES, *COMBUSTIVEIS, "turbo", "4x2", "4x4", "16v", "8v",
                         "automatico", "automatica", "manual", "aut", "mec"])


def _palavras(texto):
    return " ".join(re.findall(r"[a-z0-9.]+", titulo.normalizar(texto)))


@lru_cache(maxsize=1)
def carregar_base():
    """Devolve {marca: [(versão, ano, combustível)]} só do que foi baixado por inteiro.

    Uma linha "Ram|Rampage" no arquivo libera só esse modelo; a marca fica
    marcada como parcial em base.parciais.
    """
    base = Base()
    if not ARQUIVO_CARROS.exists() or not ARQUIVO_COMPLETAS.exists():
        return base
    completas, modelos = set(), {}
    for item in ARQUIVO_COMPLETAS.read_text(encoding="utf-8").splitlines():
        marca, _, modelo = item.strip().partition("|")
        if modelo:
            modelos.setdefault(titulo.normalizar(marca), []).append(f" {_palavras(modelo)} ")
        else:
            completas.add(titulo.normalizar(marca))
    base.parciais = set(modelos) - completas
    with ARQUIVO_CARROS.open(encoding="utf-8-sig", newline="") as arquivo:
        for linha in csv.DictReader(arquivo, delimiter=";"):
            marca = titulo.normalizar(linha["marca"])
            versao = f" {_palavras(linha['versao'])} "
            if marca in completas or versao.startswith(tuple(modelos.get(marca, []))):
                base.setdefault(marca, []).append(
                    (versao, int(linha["ano"]), titulo.normalizar(linha["combustivel"])))
    return base


class Base(dict):
    parciais = frozenset()


def _versoes(carros, modelo):
    """Versões do modelo: primeiro as que começam com o nome, senão as que o contêm."""
    nome = _palavras(re.sub(r"\s+G[1-8]$", "", modelo))
    if not nome:
        return []
    inicios = tuple(f" {n} " for n in [nome, *OUTROS_NOMES.get(nome, [])])
    return ([c for c in carros if c[0].startswith(inicios)]
            or [c for c in carros if f" {nome} " in c[0]])


def _conhecido(marca, modelo):
    """O carro está no banco de reconhecimento (veiculos.csv)?"""
    procurado = (titulo.normalizar(marca),
                 titulo.normalizar(re.sub(r"\s+G[1-8]$", "", modelo)))
    return any((titulo.normalizar(ma), titulo.normalizar(mo)) == procurado
               for _, ma, mo in titulo.carregar_veiculos())


def _escrever(anos):
    faixas = []
    for ano in sorted(anos):
        if faixas and ano == faixas[-1][1] + 1:
            faixas[-1][1] = ano
        else:
            faixas.append([ano, ano])
    return " / ".join(str(a) if a == b else f"{a} a {b}" for a, b in faixas)


def _separar(linha):
    """"Fiat - Toro 2015 a 2020" -> ("Fiat", ["Toro"], ["2015 a 2020"], resto)."""
    marca, resto = linha.split(" - ", 1)
    normal = _com_ponto(titulo.normalizar(resto))
    achados = sorted(titulo._achar_anos(normal))
    nomes = resto[:achados[0][0]] if achados else resto
    nomes = re.sub(r"(?<![\d.])[0-6][.,]\d(?![\d.])", " ", nomes)
    nomes = re.sub(rf"(?i)\b({FORA_DO_NOME})\b", " ", nomes)
    modelos = [" ".join(n.split()) for n in nomes.split(",") if n.strip()]
    return marca.strip(), modelos, [a[2] for a in achados], normal


def _com_ponto(texto):
    """"2,0" vale o mesmo que "2.0"."""
    return re.sub(r"(?<![\d.,])([0-6]),(\d)(?![\d.,])", r"\1.\2", texto)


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


def _tokens(versao):
    return [t.strip(".") for t in versao[0].split()]


def _pedidos(texto):
    """Características citadas no texto: [(tipo, nome, teste de uma versão)]."""
    pedidos = []

    def pedir(tipo, nome, teste):
        if all(p[1] != nome for p in pedidos):
            pedidos.append((tipo, nome, teste))

    def tem(palavra):
        return re.search(rf"\b{palavra}\b", texto)

    for c in CILINDRADA.findall(texto):
        pedir("motor", f"motor {c}", lambda v, c=c: f" {c} " in v[0])
    for c in COMBUSTIVEIS:
        if tem(c):
            pedir("combustivel", c.title(), lambda v, c=c: v[2] in COMBUSTIVEIS[c])
    if tem("4x4"):
        pedir("tracao", "tração 4x4", lambda v: bool(TRACAO_4X4 & set(_tokens(v))))
    if tem("4x2"):
        pedir("tracao", "tração 4x2", lambda v: not TRACAO_4X4 & set(_tokens(v)))
    for n in ("8v", "16v"):
        if tem(n):  # a FIPE nem sempre informa as válvulas: sem informação, vale
            pedir("valvulas", n.upper(), lambda v, n=n: n in _tokens(v)
                  or not any(re.fullmatch(r"\d+v", t) for t in _tokens(v)))
    if tem("turbo"):
        pedir("turbo", "Turbo", lambda v: v[2] == "diesel" or bool(TURBO & set(_tokens(v))))
    for padrao in CAMBIO:
        for achado in re.findall(padrao, texto):
            if achado.startswith("aut"):
                pedir("cambio", "câmbio automático", lambda v: "mec" not in _tokens(v))
            else:
                pedir("cambio", "câmbio manual", lambda v: not any(
                    t.startswith(("aut", "cvt", "tip", "at")) and t != "attractive"
                    for t in _tokens(v)))
    for nome in VERSOES:
        if tem(nome):  # a FIPE abrevia: "Long." é Longitude, "Lim." é Limited
            pedir("versao", f"versão {nome.title()}", lambda v, n=nome: any(
                len(t) >= 3 and n.startswith(t) for t in _tokens(v)))
    return pedidos


def _problemas(nome, versoes, anos, texto):
    """O que o texto diz que não existe na FIPE para esse carro."""
    pedidos = _pedidos(texto)
    do_periodo = [v for v in versoes if v[1] in anos] or versoes
    avisos = []
    for tipo, rotulo, teste in pedidos:
        if any(teste(v) for v in do_periodo):
            continue
        if any(teste(v) for v in versoes):
            avisos.append(f"{nome}: não tem {rotulo} nesses anos.")
        elif tipo == "motor":
            motores = sorted({m for v in versoes for m in CILINDRADA.findall(v[0])})
            avisos.append(f"{nome}: não existe {rotulo} na FIPE "
                          f"(existe: {', '.join(motores)}).")
        else:
            avisos.append(f"{nome}: não existe {rotulo} na FIPE.")
    tipos = [p[0] for p in pedidos]
    if (not avisos and len(tipos) > 1 and len(set(tipos)) == len(tipos)
            and not any(all(p[2](v) for p in pedidos) for v in do_periodo)):
        avisos.append(f"{nome}: não existe {' + '.join(p[1] for p in pedidos)} juntos.")
    return avisos


def _trechos(anuncio, lista_colada):
    """Os textos digitados, um trecho por vez: (de onde veio, texto)."""
    if anuncio:
        yield "Título", anuncio
    blocos, soltas = lista._blocos(lista_colada)
    for bloco in blocos:
        yield "Lista", " ".join(bloco.values())
    for linha in soltas:
        yield "Lista", linha


def conferir_textos(anuncio="", lista_colada="", base=None, veiculos=None):
    """Confere o que foi digitado, mesmo o que não vai para a imagem."""
    base = carregar_base() if base is None else base
    veiculos = veiculos if veiculos is not None else titulo.carregar_veiculos()
    avisos = []
    for origem, texto in _trechos(anuncio, lista_colada):
        achados, resto = titulo._achar_veiculos(
            _com_ponto(titulo.normalizar(texto)), veiculos)
        carros = [a[2] for a in sorted(achados)]
        # Com marca fora da base não dá para saber de quem é a característica.
        if not carros or any(titulo.normalizar(m) not in base for m, _ in carros):
            continue
        versoes = [v for marca, modelo in carros
                   for v in _versoes(base[titulo.normalizar(marca)], modelo)]
        if not versoes:
            continue
        existentes = {v[1] for v in versoes}
        anos = set()
        for _, _, periodo in titulo._achar_anos(resto):
            anos |= _anos_do_periodo(periodo, existentes)[0]
        nome = ", ".join(dict.fromkeys(f"{m} {mo}" for m, mo in carros))
        for aviso in _problemas(nome, versoes, anos, resto):
            avisos.append((origem, aviso))
    return avisos


def conferir(linhas, base=None):
    """Devolve (avisos, linhas corrigidas, marcas que não foram conferidas)."""
    base = carregar_base() if base is None else base
    avisos, corrigidas, sem_base = [], [], []
    versoes_da_linha = []  # versões do carro da linha de cima, para conferir o motor
    anos_da_linha = set()
    nome_da_linha = ""

    for linha in linhas:
        if " - " not in linha:  # linha de motor: "2.0 Flex 4x2 | 2.0 Diesel 4x4"
            partes = []
            for parte in linha.split(" | "):
                texto = _com_ponto(titulo.normalizar(parte))
                # "(2019 a 2020)" limita os anos só daquele motor.
                anos = set(anos_da_linha)
                for _, _, periodo in titulo._achar_anos(texto):
                    if versoes_da_linha:
                        anos = _anos_do_periodo(periodo, {v[1] for v in versoes_da_linha})[0]
                novos = (_problemas(nome_da_linha, versoes_da_linha, anos, texto)
                         if versoes_da_linha else [])
                if novos:
                    avisos += novos
                else:
                    partes.append(parte)
            if partes:
                corrigidas.append(" | ".join(partes))
            continue

        marca, modelos, periodos, resto = _separar(linha)
        versoes_da_linha, nome_da_linha = [], f"{marca} {', '.join(modelos)}"
        anos_da_linha = set()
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
            # Carro conhecido que a FIPE chama por outro nome (BMW Série 3, A10):
            # não dá para conferir, e acusar erro seria falso.
            if not versoes and (titulo.normalizar(marca) in getattr(base, "parciais", ())
                                or _conhecido(marca, modelo)):
                if f"{marca} {modelo}" not in sem_base:
                    sem_base.append(f"{marca} {modelo}")
                grupos.setdefault(" / ".join(periodos), []).append(modelo)
                continue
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
            anos_da_linha |= validos
            avisos += _problemas(f"{marca} {modelo}", versoes, validos, resto)
            grupos.setdefault(" / ".join(t for t in textos if t), []).append(modelo)

        if not mudou:
            corrigidas.append(linha)
            continue
        for anos, nomes in grupos.items():
            # Sem nenhum ano válido não há o que sugerir: a linha fica como está.
            corrigidas.append(f"{marca} - {', '.join(nomes)} {anos}" if anos else linha)

    return list(dict.fromkeys(avisos)), corrigidas, sem_base


def tudo(linhas, anuncio="", lista_colada="", base=None):
    """Confere as linhas da imagem e também o que foi digitado."""
    base = carregar_base() if base is None else base
    avisos, corrigidas, sem_base = conferir(linhas, base)
    ditos = {a.split(": ", 1)[1] for a in avisos}
    for origem, aviso in conferir_textos(anuncio, lista_colada, base):
        if aviso.split(": ", 1)[1] not in ditos:
            ditos.add(aviso.split(": ", 1)[1])
            avisos.append(f"{origem}: {aviso}")
    return avisos + titulo.duvidas(anuncio), corrigidas, sem_base
