import shutil
import tempfile
import unittest
from pathlib import Path

import banco
import titulo


class TestBanco(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arquivo = Path(pasta.name) / "veiculos.csv"
        shutil.copyfile(titulo.ARQUIVO_VEICULOS, self.arquivo)

    def extrair(self, texto):
        return titulo.extrair(texto, titulo.carregar_veiculos(self.arquivo))

    def test_aprende_e_passa_a_reconhecer(self):
        self.assertEqual(self.extrair("Farol Dolphin 2023/2024"), [])
        novos = banco.aprender(["BYD - Dolphin 2023 a 2024", "1.0 Flex"], self.arquivo)
        self.assertEqual(novos, ["BYD - Dolphin"])
        self.assertEqual(self.extrair("Farol Dolphin 2023/2024"),
                         ["BYD - Dolphin 2023 a 2024"])

    def test_nao_repete_o_que_ja_conhece(self):
        antes = self.arquivo.read_text(encoding="utf-8")
        linhas = ["Volkswagen - Polo, Virtus 2018 a 2025", "Volkswagen - Gol G5 2009",
                  "Peugeot - 2008 2015 a 2019", "Fiat - Uno"]
        self.assertEqual(banco.aprender(linhas, self.arquivo), [])
        self.assertEqual(self.arquivo.read_text(encoding="utf-8"), antes)

    def test_modelo_numerico_exige_a_marca(self):
        banco.aprender(["BMW - 320 2015 a 2018"], self.arquivo)
        self.assertIn("BMW;320;bmw 320", self.arquivo.read_text(encoding="utf-8"))

    def test_confere_o_que_veio_da_ia(self):
        texto, erros = banco.conferir("```\nmarca;modelo;x\nBYD;Dolphin;dolphin\n```")
        self.assertEqual(erros, [])
        self.assertEqual(texto, banco.CABECALHO + "\nBYD;Dolphin;dolphin\n")
        self.assertTrue(banco.conferir("Claro! Aqui está a lista:")[1])

    def test_salvar_guarda_a_anterior(self):
        antes = self.arquivo.read_text(encoding="utf-8")
        banco.salvar(banco.CABECALHO + "\nBYD;Dolphin;dolphin\n", self.arquivo)
        anterior = self.arquivo.with_name("veiculos_anterior.csv")
        self.assertEqual(anterior.read_text(encoding="utf-8"), antes)


if __name__ == "__main__":
    unittest.main()
