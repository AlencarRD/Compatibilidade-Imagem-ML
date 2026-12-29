import unittest

from conferir import carregar_base, conferir

BASE = {
    "fiat": [(" toro 1.8 16v flex aut. ", ano, "flex") for ano in range(2016, 2022)]
    + [(" toro volcano 2.0 16v 4x4 diesel aut. ", ano, "diesel") for ano in range(2017, 2022)],
}


class TestConferir(unittest.TestCase):
    def test_linha_certa_nao_avisa(self):
        linhas = ["Fiat - Toro 2017 a 2021", "1.8 Flex | 2.0 Diesel 4x4"]
        self.assertEqual(conferir(linhas, BASE), ([], linhas, []))

    def test_ano_que_nao_existe_e_corrigido(self):
        avisos, corrigidas, _ = conferir(["Fiat - Toro 2014 a 2021"], BASE)
        self.assertEqual(len(avisos), 1)
        self.assertIn("2014 a 2015", avisos[0])
        self.assertEqual(corrigidas, ["Fiat - Toro 2016 a 2021"])

    def test_motor_que_nao_existe_sai_da_linha(self):
        avisos, corrigidas, _ = conferir(
            ["Fiat - Toro 2017 a 2021", "1.8 Flex | 3.0 Diesel"], BASE)
        self.assertEqual(len(avisos), 1)
        self.assertEqual(corrigidas, ["Fiat - Toro 2017 a 2021", "1.8 Flex"])

    def test_marca_nao_baixada_nao_gera_aviso(self):
        self.assertEqual(conferir(["Ram - Rampage 1990"], BASE),
                         ([], ["Ram - Rampage 1990"], ["Ram"]))

    def test_modelo_desconhecido_avisa_sem_mudar(self):
        avisos, corrigidas, _ = conferir(["Fiat - Xyz 2020"], BASE)
        self.assertEqual(len(avisos), 1)
        self.assertEqual(corrigidas, ["Fiat - Xyz 2020"])

    def test_base_de_verdade(self):
        base = carregar_base()
        self.assertNotIn("chevrolet", base)  # incompleta: não é conferida
        linhas = ["Jeep - Renegade, Compass 2017 a 2021", "Fiat - Mille 2010",
                  "Volkswagen - Gol G5, Voyage 2010 a 2012", "Fiat - Fiorino 2017 a 2021",
                  "Renault - Oroch 2018", "Volkswagen - T-Cross, Up 2020"]
        self.assertEqual(conferir(linhas, base)[0], [])
        self.assertTrue(conferir(["Fiat - Toro 2010"], base)[0])


if __name__ == "__main__":
    unittest.main()
