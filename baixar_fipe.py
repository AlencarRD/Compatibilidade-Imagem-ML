"""Baixa da tabela FIPE os carros de algumas marcas: versão, ano e combustível.

Só lê texto (JSON) e grava o arquivo carros_fipe.csv. Se o limite diário do
serviço acabar, rode de novo no dia seguinte: ele continua de onde parou.
"""
import csv
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://parallelum.com.br/fipe/api/v2/cars"
PASTA = Path(__file__).parent
GUARDADOS = PASTA / ".cache" / "fipe"
SAIDA = PASTA / "carros_fipe.csv"
COMPLETAS = PASTA / "carros_fipe_completas.txt"

# Em ordem de prioridade: se o limite do dia acabar, as primeiras já estão salvas.
MARCAS = ["Jeep", "VW - VolksWagen", "Fiat", "Renault", "GM - Chevrolet",
          "Ford", "Toyota", "Hyundai", "Honda"]


class LimiteDoDia(Exception):
    pass


def conferir(dados):
    """Aceita somente uma lista de itens com 'code' e 'name' em texto."""
    if not isinstance(dados, list) or not all(
            isinstance(d, dict) and isinstance(d.get("code"), str)
            and isinstance(d.get("name"), str) for d in dados):
        raise ValueError("resposta inesperada do serviço")
    return dados


def pedir(caminho):
    arquivo = GUARDADOS / (caminho.strip("/").replace("/", "_") + ".json")
    if arquivo.exists():
        return json.loads(arquivo.read_text(encoding="utf-8"))
    pedido = urllib.request.Request(BASE + caminho, headers={"User-Agent": "consulta-carros"})
    try:
        with urllib.request.urlopen(pedido, timeout=30) as resposta:
            dados = conferir(json.loads(resposta.read(5_000_000).decode("utf-8")))
    except urllib.error.HTTPError as erro:
        if erro.code == 429:
            raise LimiteDoDia from erro
        raise
    arquivo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    time.sleep(1.5)  # o serviço pede para não exagerar por minuto
    return dados


def linhas_do_ano(marca, ano, modelos):
    """'2017-5' com o nome '2017 Flex' vira ano 2017 e combustível Flex."""
    numero = ano["code"].split("-")[0]
    if numero == "32000":  # "zero km": não diz o ano
        return []
    combustivel = ano["name"].partition(" ")[2]
    return [(marca, m["name"], int(numero), combustivel) for m in modelos]


def baixar():
    GUARDADOS.mkdir(parents=True, exist_ok=True)
    linhas, completas, completo = set(), [], True
    try:
        codigos = {m["name"]: m["code"] for m in pedir("/brands")}
        for nome in MARCAS:
            marca = nome.split(" - ")[-1].replace("VolksWagen", "Volkswagen")
            for ano in pedir(f"/brands/{codigos[nome]}/years"):
                modelos = pedir(f"/brands/{codigos[nome]}/years/{ano['code']}/models")
                linhas.update(linhas_do_ano(marca, ano, modelos))
            completas.append(marca)
            print(marca, "ok", flush=True)
    except LimiteDoDia:
        completo = False
        print("Limite do dia atingido. Rode de novo amanhã para continuar.")
    with SAIDA.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.writer(f, delimiter=";")
        escritor.writerow(["marca", "versao", "ano", "combustivel"])
        escritor.writerows(sorted(linhas))
    COMPLETAS.write_text("".join(f"{m}\n" for m in completas), encoding="utf-8")
    print(f"{len(linhas)} linhas em {SAIDA.name}; completo: {completo}")


if __name__ == "__main__":
    baixar()
