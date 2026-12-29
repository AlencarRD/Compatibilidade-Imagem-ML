import unittest

from lista import resumir

BLOCOS = """Montadora: Jeep;
Modelo: Compass;
Ano: 2017, 2018, 2019, 2020, 2021, 2022, 2023;
Motor: 2.0 Flex automático 6 marchas 4x2.

Montadora: Jeep;
Modelo: Compass;
Ano: 2017, 2018, 2019, 2020, 2021, 2022, 2023;
Motor: 2.0 Turbo Diesel automático 9 marchas 4x4.

Compatível conforme aplicação da peça."""

SOLTAS = """Veículos (aplicações):
Jeep Compass 2.0 Trailhawk Aut. 5p 2017/2024
Jeep Compass 2.0 Trailhawk Aut. 5p 1660 mm 2021
Jeep Compass 2.0 Trailhawk Aut. 5p 9 marchas 2021
Jeep COMPASS TRAILHAWK 2.0 DIESEL 4X4 2.0 2017/2022"""


class TestLista(unittest.TestCase):
    def test_blocos(self):
        self.assertEqual(resumir(BLOCOS), (
            ["Jeep - Compass 2017 a 2023",
             "2.0 Flex 4x2 | 2.0 Turbo Diesel 4x4"], []))

    def test_linhas_soltas(self):
        self.assertEqual(resumir(SOLTAS), (
            ["Jeep - Compass 2017 a 2024", "2.0 Trailhawk Diesel 4x4"], []))

    def test_sem_motor_junta_modelos_iguais(self):
        texto = "VW Polo 1.0 2018/2025\nVW Virtus 1.6 2018/2025"
        self.assertEqual(resumir(texto, mostrar_motor=False)[0],
                         ["Volkswagen - Polo, Virtus 2018 a 2025"])

    def test_mesmo_motor_tambem_junta(self):
        texto = "VW Polo 1.6 Flex 2018/2025\nVW Virtus 1.6 Flex 2018/2025"
        self.assertEqual(resumir(texto)[0],
                         ["Volkswagen - Polo, Virtus 2018 a 2025", "1.6 Flex"])

    def test_anos_com_buraco(self):
        self.assertEqual(resumir("Fiat Uno 2010/2012\nFiat Uno 2015", False)[0],
                         ["Fiat - Uno 2010 a 2012 / 2015"])

    def test_avisa_o_que_nao_entendeu(self):
        linhas, ignoradas = resumir("BYD Dolphin 2023/2024\nFiat Uno 2010")
        self.assertEqual(ignoradas, ["BYD Dolphin 2023/2024"])
        self.assertEqual(linhas, ["Fiat - Uno 2010"])


if __name__ == "__main__":
    unittest.main()
