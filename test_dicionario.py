import tempfile
import unittest
from pathlib import Path

import banco
import titulo


class Grafias(unittest.TestCase):
    def test_junto_separado_e_hifen(self):
        for escrito in ("Santafe", "Santa Fe", "Santa-Fe"):
            self.assertEqual(titulo.extrair(f"Painel {escrito} 2012"), ["Hyundai - Santa Fé 2012"])
        self.assertEqual(titulo.extrair("Painel Peugeot208 2015"), ["Peugeot - 208 2015"])
        self.assertEqual(titulo.extrair("Porta Hb20 S 2019"), ["Hyundai - HB20S 2019"])

    def test_nome_de_peca_nao_vira_carro(self):
        self.assertEqual(titulo.extrair("Escudo Protetor Motor Toro 2020"), ["Fiat - Toro 2020"])

    def test_modelos_novos(self):
        self.assertEqual(titulo.extrair("Farol F150 2015"), ["Ford - F-150 2015"])
        self.assertEqual(titulo.extrair("Farol Space Cross 2014"), ["Volkswagen - SpaceCross 2014"])


class Geracao(unittest.TestCase):
    def test_vale_para_a_familia(self):
        self.assertEqual(titulo.extrair("Painel Gol Voyage Saveiro G6 13/16"),
                         [f"Volkswagen - {m} G6 2013 a 2016" for m in ("Gol", "Voyage", "Saveiro")])

    def test_so_para_quem_teve_a_geracao(self):
        self.assertEqual(titulo.extrair("Painel Gol G6 Parati Strada"),
                         ["Volkswagen - Gol G6", "Volkswagen - Parati", "Fiat - Strada"])

    def test_duas_geracoes_nao_espalha(self):
        self.assertEqual(titulo.extrair("Painel Gol G5 Voyage Saveiro G6"),
                         ["Volkswagen - Gol G5", "Volkswagen - Voyage", "Volkswagen - Saveiro G6"])


class NaoReconhecidos(unittest.TestCase):
    def test_anota_so_o_que_nao_reconheceu_e_uma_vez(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "t.txt"
            for texto in ("Painel Xyz 2020", "Painel Xyz 2020", "Painel Gol 2010", ""):
                banco.anotar_nao_reconhecido(texto, arquivo)
            self.assertEqual(arquivo.read_text(encoding="utf-8").splitlines(), ["Painel Xyz 2020"])


if __name__ == "__main__":
    unittest.main()
