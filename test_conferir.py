import unittest

from conferir import carregar_base, conferir, tudo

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

    def test_motor_que_nao_existe_no_titulo(self):
        base = carregar_base()
        for texto in ("Painel Compass 2.5 2020", "Painel Compass 2,5 Flex 2020"):
            avisos = tudo(["Jeep - Compass 2020"], texto, "", base)[0]
            self.assertIn("motor 2.5", avisos[0], texto)

    def test_outras_caracteristicas(self):
        base = carregar_base()
        errados = ["Toro 1.8 Diesel", "Compass Rubicon", "Toro 2.0 Flex 4x4 2019",
                   "Renegade câmbio manual 2.0 Diesel", "Compass 1.6 2018"]
        for texto in errados:
            self.assertTrue(tudo([], texto, "", base)[0], texto)
        certos = ["Painel Compass Longitude 2.0 Flex 2018", "Compass Trailhawk 2.0 Diesel 4x4",
                  "Renegade 1.8 Flex 4x2 câmbio automático", "Vidro manual Renegade 2019",
                  "Polo 1.0 TSI Highline 2019", "Toro 2.0 Diesel Argo 1.0 2019",
                  "Moldura Toro 1.8 16V 2018"]
        for texto in certos:
            self.assertEqual(tudo([], texto, "", base)[0], [], texto)

    def test_lista_colada_em_blocos(self):
        lista = "Montadora: Jeep;\nModelo: Compass;\nAno: 2019, 2020;\nMotor: 2.5 Flex."
        self.assertTrue(tudo([], "", lista, carregar_base())[0])

    def test_carro_conhecido_com_outro_nome_na_fipe_nao_acusa_erro(self):
        avisos, _, sem_base = conferir(["Chevrolet - A10 1985"], carregar_base())
        self.assertEqual((avisos, sem_base), ([], ["Chevrolet A10"]))

    def test_base_de_verdade(self):
        base = carregar_base()
        linhas = ["Jeep - Renegade, Compass 2017 a 2021", "Fiat - Mille 2010",
                  "Volkswagen - Gol G5, Voyage 2010 a 2012", "Fiat - Fiorino 2017 a 2021",
                  "Renault - Oroch 2018", "Volkswagen - T-Cross, Up 2020"]
        self.assertEqual(conferir(linhas, base)[0], [])
        self.assertTrue(conferir(["Fiat - Toro 2010"], base)[0])


if __name__ == "__main__":
    unittest.main()
