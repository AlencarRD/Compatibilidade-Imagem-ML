"""Testa a página por dentro, só neste computador e em pasta temporária."""
import base64
import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import servidor

SENHA_DE_TESTE = "teste-123"


class TestValidade(unittest.TestCase):
    def test_um_dia_util(self):
        self.assertEqual(servidor.vale_ate(date(2026, 12, 29)), date(2026, 12, 30))  # terça
        self.assertEqual(servidor.vale_ate(date(2027, 1, 1)), date(2027, 1, 4))  # sexta
        self.assertEqual(servidor.vale_ate(date(2027, 1, 2)), date(2027, 1, 4))  # sábado


class TestPagina(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        (self.pasta / "senha.txt").write_text(SENHA_DE_TESTE, encoding="utf-8")
        for nome, valor in (("ARQUIVO_SENHA", self.pasta / "senha.txt"),
                            ("ENVIADAS", self.pasta / "enviadas"),
                            ("PRONTAS", self.pasta / "prontas"),
                            ("ACESSOS", self.pasta / "acessos.log")):
            remendo = patch.object(servidor, nome, valor)
            remendo.start()
            self.addCleanup(remendo.stop)
        remendo = patch.object(servidor.banco, "aprender", return_value=[])
        remendo.start()
        self.addCleanup(remendo.stop)
        self.web = servidor.Servidor(("127.0.0.1", 0), servidor.Atendente)
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.addCleanup(self.web.server_close)
        self.addCleanup(self.web.shutdown)

    def pedir(self, caminho, corpo=None, senha=SENHA_DE_TESTE, da_pagina=True):
        cabecalhos = {"X-Pagina": "1"} if da_pagina else {}
        if senha:
            cabecalhos["Authorization"] = "Basic " + base64.b64encode(
                f"x:{senha}".encode()).decode()
        if isinstance(corpo, dict):
            corpo = json.dumps(corpo).encode()
        pedido = urllib.request.Request(
            f"http://127.0.0.1:{self.web.server_port}{caminho}", corpo, cabecalhos)
        try:
            with urllib.request.urlopen(pedido, timeout=30) as resposta:
                return resposta.status, resposta.read()
        except urllib.error.HTTPError as erro:
            return erro.code, erro.read()

    def test_sem_senha_ou_de_outro_site_e_recusado(self):
        self.assertEqual(self.pedir("/", senha="")[0], 401)
        self.assertEqual(self.pedir("/", senha="errada")[0], 401)
        self.assertEqual(self.pedir("/api/ler", {"titulo": "x"}, da_pagina=False)[0], 400)
        self.assertEqual(self.pedir("/senha.txt")[0], 404)

    def test_enviar_ler_montar_salvar_e_baixar(self):
        saida = io.BytesIO()
        Image.new("RGB", (300, 200), "gray").save(saida, "PNG")
        codigo, corpo = self.pedir("/api/foto", saida.getvalue())
        self.assertEqual(codigo, 200)
        identificador = json.loads(corpo)["id"]
        _, corpo = self.pedir("/api/ler", {"titulo": "Painel Toro 2017/2020"})
        linhas = json.loads(corpo)["linhas"]
        self.assertEqual(linhas, ["Fiat - Toro 2017 a 2020"])
        pedido = {"id": identificador, "linhas": linhas, "tirar": False,
                  "fundo": "Branco", "nome": "../Painel Toro"}
        codigo, corpo = self.pedir("/api/previa", pedido)
        self.assertEqual((codigo, json.loads(corpo)["avisos"]), (200, []))
        codigo, corpo = self.pedir("/api/salvar", pedido)
        arquivo = json.loads(corpo)["arquivo"]
        self.assertTrue((self.pasta / "prontas" / arquivo).exists())
        codigo, corpo = self.pedir("/pronta/" + urllib.request.quote(arquivo))
        self.assertEqual((codigo, corpo[:2]), (200, b"\xff\xd8"))

    def test_pincel_restaura_o_que_o_recorte_apagou(self):
        saida = io.BytesIO()
        Image.new("RGB", (300, 200), "gray").save(saida, "PNG")
        identificador = json.loads(self.pedir("/api/foto", saida.getvalue())[1])["id"]
        vazia = Image.new("RGBA", (300, 200), (0, 0, 0, 0))
        with patch.object(servidor.recorte, "recortar", return_value=vazia):
            codigo, corpo = self.pedir("/api/recorte", {"id": identificador, "limpar": False})
            self.assertEqual((codigo, sorted(json.loads(corpo))), (200, ["areas", "original", "recorte"]))
            pedido = {"id": identificador, "linhas": ["Fiat - Toro 2017"], "limpar": False,
                      "tracos": [[False, 0.1, [[0.5, 0.5]]]]}
            with patch.object(servidor.imagem, "montar_paginas", return_value=[vazia]) as montar:
                servidor.montar(pedido)
            peca = montar.call_args[0][0]
        self.assertEqual(peca.getpixel((150, 100)), (128, 128, 128, 255))
        self.assertEqual(peca.getpixel((5, 5))[3], 0)

    def test_nome_da_imagem_e_o_titulo(self):
        self.assertEqual(servidor._nome({"titulo": "Painel Gol G6 13/16", "nome": "100088"}),
                         "Painel Gol G6 13-16")
        self.assertEqual(servidor._nome({"titulo": "  ", "nome": "100088"}), "100088")
        self.assertEqual(servidor._nome({}), "foto")
        servidor.PRONTAS.mkdir()
        (servidor.PRONTAS / "2026-12-30_Painel Toro_1de2_a82efb.jpg").write_bytes(b"x")
        pedido = urllib.request.Request(
            f"http://127.0.0.1:{self.web.server_port}/pronta/"
            + urllib.request.quote("2026-12-30_Painel Toro_1de2_a82efb.jpg"),
            headers={"Authorization": "Basic " + base64.b64encode(b"a:segredo").decode()})
        with patch.object(servidor, "senha", return_value="segredo"), \
                urllib.request.urlopen(pedido, timeout=30) as resposta:
            self.assertTrue(resposta.headers["Content-Disposition"].endswith(
                "Painel%20Toro_1de2.jpg"))

    def test_imagens_da_marca(self):
        self.assertEqual(self.pedir("/marca/logo.png")[0], 200)
        self.assertEqual(self.pedir("/marca/../senha.txt")[0], 404)

    def test_arquivo_que_nao_e_foto(self):
        self.assertEqual(self.pedir("/api/foto", b"ola")[0], 400)

    def test_limpeza_so_apaga_as_vencidas(self):
        servidor.PRONTAS.mkdir()
        for nome in ("2027-01-01_a.jpg", "2027-01-04_b.jpg", "minha.jpg"):
            (servidor.PRONTAS / nome).write_bytes(b"x")
        servidor.limpar_vencidas(date(2027, 1, 4))  # segunda: a de sexta ainda vale
        self.assertEqual(len(list(servidor.PRONTAS.iterdir())), 3)
        servidor.limpar_vencidas(date(2027, 1, 5))
        self.assertEqual(sorted(a.name for a in servidor.PRONTAS.iterdir()),
                         ["2027-01-04_b.jpg", "minha.jpg"])


class TestDownloadAutomatico(unittest.TestCase):
    def test_repete_ate_completar(self):
        with patch.object(servidor.baixar_fipe, "baixar",
                          side_effect=[RuntimeError("fora do ar"), False, True]) as baixar, \
                patch.object(servidor.logging, "exception"):
            servidor.completar_base(intervalo=0)
        self.assertEqual(baixar.call_count, 3)

    def test_sem_internet_nao_apaga_a_base(self):
        import baixar_fipe
        with tempfile.TemporaryDirectory() as pasta:
            saida = Path(pasta) / "carros.csv"
            saida.write_text("antiga", encoding="utf-8")
            with patch.object(baixar_fipe, "pedir", side_effect=OSError), \
                    patch.object(baixar_fipe, "SAIDA", saida), \
                    patch.object(baixar_fipe, "GUARDADOS", Path(pasta)), \
                    patch.object(baixar_fipe.logging, "exception"):
                self.assertFalse(baixar_fipe.baixar())
            self.assertEqual(saida.read_text(encoding="utf-8"), "antiga")


if __name__ == "__main__":
    unittest.main()
