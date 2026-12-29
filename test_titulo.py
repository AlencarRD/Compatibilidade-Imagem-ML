import unittest

import titulo

from titulo import extrair


class TestTitulo(unittest.TestCase):
    def test_exemplo_do_dono(self):
        self.assertEqual(
            extrair("Moldura Rapid Lateral Esquerdo Fiorino Ram Pro Master 17/21"),
            ["Fiat - Fiorino 2017 a 2021", "Ram - Pro Master Rapid 2017 a 2021"])

    def test_formas_de_escrever_o_ano(self):
        for escrito in ("2017/2021", "2017 a 2021", "17-21", "17 A 21",
                        "2017 2018 2019 2020 2021"):
            self.assertEqual(extrair(f"Farol Fiorino {escrito}"),
                             ["Fiat - Fiorino 2017 a 2021"], escrito)

    def test_anos_diferentes_por_veiculo(self):
        self.assertEqual(extrair("Lanterna Gol 08/12 Palio 10/15"),
                         ["Volkswagen - Gol 2008 a 2012", "Fiat - Palio 2010 a 2015"])

    def test_geracao_motor_e_virada_do_seculo(self):
        self.assertEqual(extrair("Coxim Gol G5 1.0/1.6 99/05"),
                         ["Volkswagen - Gol G5 1999 a 2005"])

    def test_nome_composto(self):
        self.assertEqual(extrair("Vidro Grand Siena 2013 em diante"),
                         ["Fiat - Grand Siena 2013 em diante"])

    def test_modelo_que_parece_ano(self):
        self.assertEqual(extrair("Capa Peugeot 2008 2015/2019"),
                         ["Peugeot - 2008 2015 a 2019"])
        self.assertEqual(extrair("Capa Gol 2008"), ["Volkswagen - Gol 2008"])

    def test_sem_veiculo(self):
        self.assertEqual(extrair("Parafuso universal 10/15"), [])


class TestNomesCurtos(unittest.TestCase):
    VEICULOS = [("audi a4", "Audi", "A4"), ("gol", "Volkswagen", "Gol"),
                ("d20", "Chevrolet", "D20"), ("a4", "Audi", "A4")]

    def test_sozinho_reconhece_e_pede_conferencia(self):
        self.assertEqual(titulo.extrair("Painel D20 1995", self.VEICULOS),
                         ["Chevrolet - D20 1995"])
        self.assertIn("Confira", titulo.duvidas("Painel D20 1995", self.VEICULOS)[0])

    def test_com_marca_nao_tem_duvida(self):
        for texto in ("Painel Audi A4 2015", "Lanterna GM D20 1995", "D20 Chevrolet 1995"):
            self.assertEqual(titulo.duvidas(texto, self.VEICULOS), [], texto)

    def test_ignorado_quando_ha_carro_de_nome_claro(self):
        texto = "Parafuso A4 Gol 2015"
        self.assertEqual(titulo.extrair(texto, self.VEICULOS), ["Volkswagen - Gol 2015"])
        self.assertIn("Ignorei", titulo.duvidas(texto, self.VEICULOS)[0])


if __name__ == "__main__":
    unittest.main()
