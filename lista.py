"""Resume uma lista de compatibilidades colada (de catálogo ou anúncio).

Aceita blocos "Montadora: / Modelo: / Ano: / Motor:" e linhas soltas como
"Jeep Compass 2.0 Trailhawk Aut. 5p 2017/2024". Junta os anos de cada veículo
para a lista caber na imagem. Não usa inteligência artificial.
"""
import re

import titulo

CAMPO = re.compile(
    r"^\W*(montadora|marca|modelo|anos?|motor(?:izacao)?|versao)\s*:\s*(.*)$")

# Como cada informação do motor aparece escrita na imagem, nesta ordem.
TERMOS = [
    ("cilindrada", r"(?<![\d.])[0-6]\.\d(?![\d.])", None),
    ("8v", r"\b8v\b", "8V"), ("16v", r"\b16v\b", "16V"),
    ("turbo", r"\bturbo\b", "Turbo"), ("tsi", r"\btsi\b", "TSI"),
    ("tdi", r"\btdi\b", "TDI"), ("mpi", r"\bmpi\b", "MPI"),
    *[(v, rf"\b{v}\b", v.title()) for v in (
        "trailhawk", "longitude", "limited", "overland", "sport", "highline",
        "comfortline", "trendline", "adventure", "trekking", "freedom",
        "volcano", "ranch", "attractive", "essence")],
    ("flex", r"\bflex\b", "Flex"), ("diesel", r"\bdiesel\b", "Diesel"),
    ("gasolina", r"\bgasolina\b", "Gasolina"), ("etanol", r"\b(?:etanol|alcool)\b", "Etanol"),
    ("4x2", r"\b4x2\b", "4x2"), ("4x4", r"\b4x4\b", "4x4"),
]


def _motor(texto):
    """Devolve o conjunto de informações de motor: {(ordem, texto), ...}."""
    achados = set()
    for ordem, (_, padrao, nome) in enumerate(TERMOS):
        for m in re.finditer(padrao, texto):
            achados.add((ordem, nome or m.group()))
    return frozenset(achados)


def _anos(periodos):
    """Transforma ["2017 a 2019", "2021"] em um conjunto de anos e os avulsos."""
    anos, outros = set(), set()
    for periodo in periodos:
        numeros = [int(n) for n in re.findall(r"\d{4}", periodo)]
        if "diante" in periodo or periodo.startswith("até"):
            outros.add(periodo)
        else:
            anos.update(range(numeros[0], numeros[-1] + 1))
    return anos, outros


def _escrever_anos(anos, outros):
    faixas = []
    for ano in sorted(anos):
        if faixas and ano == faixas[-1][1] + 1:
            faixas[-1][1] = ano
        else:
            faixas.append([ano, ano])
    partes = [str(de) if de == ate else f"{de} a {ate}" for de, ate in faixas]
    return " / ".join(partes + sorted(outros))


def _blocos(texto):
    """Separa os blocos "campo: valor" das linhas soltas."""
    blocos, soltas, atual = [], [], {}
    for linha in texto.splitlines():
        m = CAMPO.match(titulo.normalizar(linha))
        if not m:
            if linha.strip():
                soltas.append(linha.strip())
            continue
        campo = {"marca": "montadora", "anos": "ano", "motorizacao": "motor",
                 "versao": "motor"}.get(m.group(1), m.group(1))
        valor = linha.split(":", 1)[1].strip(" ;.")
        if atual and (campo == "montadora" or (campo in atual and campo != "motor")):
            blocos.append(atual)
            atual = {}
        atual[campo] = f"{atual[campo]} {valor}" if campo in atual else valor
    if atual:
        blocos.append(atual)
    return blocos, soltas


def ler(texto, veiculos=None):
    """Devolve (registros, linhas com ano que não foram entendidas)."""
    veiculos = veiculos if veiculos is not None else titulo.carregar_veiculos()
    registros, ignoradas = [], []
    blocos, soltas = _blocos(texto)

    for bloco in blocos:
        modelo = bloco.get("modelo", "")
        if not modelo:
            continue
        marca = bloco.get("montadora", "")
        achados, _ = titulo._achar_veiculos(
            titulo.normalizar(f"{marca} {modelo}"), veiculos)
        if len(achados) == 1:  # escreve do jeito certo (COMPASS -> Compass)
            marca, modelo = achados[0][2]
        periodos = [a[2] for a in titulo._achar_anos(titulo.normalizar(bloco.get("ano", "")))]
        registros.append((marca, modelo, periodos,
                          _motor(titulo.normalizar(bloco.get("motor", "")))))

    for linha in soltas:
        normal = titulo.normalizar(linha)
        achados, resto = titulo._achar_veiculos(normal, veiculos)
        periodos = [a[2] for a in sorted(titulo._achar_anos(resto))]
        if not achados:
            if periodos:
                ignoradas.append(linha)
            continue
        for _, _, (marca, modelo) in sorted(achados):
            registros.append((marca, modelo, periodos, _motor(resto)))
    return registros, ignoradas


def _juntar_motores(motores):
    """"2.0 Trailhawk" some dentro de "2.0 Trailhawk Diesel 4x4"."""
    for motor in sorted(motores, key=len):
        maiores = [m for m in motores if motor < m]
        if len(maiores) == 1:
            anos, outros = motores.pop(motor)
            motores[maiores[0]][0].update(anos)
            motores[maiores[0]][1].update(outros)
        elif maiores or not motor:
            if len(motores) > 1:
                motores.pop(motor)
    return motores


def resumir(texto, mostrar_motor=True, veiculos=None):
    """Devolve (linhas para a imagem, linhas do texto que não foram entendidas)."""
    registros, ignoradas = ler(texto, veiculos)
    carros = {}
    for marca, modelo, periodos, motor in registros:
        chave = (titulo.normalizar(marca), titulo.normalizar(modelo))
        carro = carros.setdefault(chave, {"marca": marca, "modelo": modelo,
                                          "anos": set(), "outros": set(), "motores": {}})
        anos, outros = _anos(periodos)
        carro["anos"] |= anos
        carro["outros"] |= outros
        do_motor = carro["motores"].setdefault(motor, (set(), set()))
        do_motor[0].update(anos)
        do_motor[1].update(outros)

    # Modelos da mesma marca, com os mesmos anos e motores, dividem a linha.
    grupos = {}
    for c in carros.values():
        todos = _escrever_anos(c["anos"], c["outros"])
        detalhes = []
        if mostrar_motor:
            for motor, (anos, outros) in _juntar_motores(c["motores"]).items():
                if not motor:
                    continue
                detalhe = " ".join(nome for _, nome in sorted(motor))
                proprios = _escrever_anos(anos, outros)
                if proprios and proprios != todos:
                    detalhe += f" ({proprios})"
                detalhes.append(detalhe)
        chave = (c["marca"], todos, " | ".join(detalhes))
        grupos.setdefault(chave, []).append(c["modelo"])

    linhas = []
    for (marca, anos, detalhe), modelos in grupos.items():
        linhas.append(f"{marca} - {', '.join(modelos)} {anos}".strip())
        if detalhe:
            linhas.append(detalhe)
    return linhas, ignoradas
