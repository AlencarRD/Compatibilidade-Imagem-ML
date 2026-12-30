import unittest

from PIL import Image

import imagem

MOTORES = [linha for carro in ("Fiat - Toro", "Jeep - Renegade", "Jeep - Compass", "Ram - Rampage")
           for linha in (f"{carro} 2017 a 2025",
                         "2.0 16V Turbo Diesel 4x4 Automático (2017 a 2021) | 1.3 Turbo Flex 4x2")]


def foto():
    return Image.new("RGBA", (600, 400), (60, 60, 60, 255))


class Formatos(unittest.TestCase):
    def test_lista_curta_sai_em_uma_foto(self):
        paginas = imagem.montar_paginas(foto(), ["Jeep - Compass 2017 a 2025"])
        self.assertEqual([p.size for p in paginas], [(1200, 1200)])

    def test_muitos_motores_saem_em_duas(self):
        self.assertEqual(len(imagem.montar_paginas(foto(), MOTORES)), 2)

    def test_formato_escolhido(self):
        self.assertEqual(len(imagem.montar_paginas(foto(), MOTORES, "uma")), 1)
        self.assertEqual(len(imagem.montar_paginas(foto(), MOTORES[:1], "duas")), 2)

    def test_lista_enorme_usa_duas_colunas_ou_avisa(self):
        self.assertEqual(len(imagem.montar_paginas(foto(), MOTORES * 2)), 2)
        with self.assertRaises(ValueError):
            imagem.montar_paginas(foto(), MOTORES * 20)

    def test_sem_linhas_so_a_peca(self):
        self.assertEqual(len(imagem.montar_paginas(foto(), [])), 1)

    def test_le_carro_anos_e_motor(self):
        grupos = imagem._grupos(["Peugeot - 208, 2008 2015 a 2018", "1.6 Flex (2015 a 2016) | 1.2"])
        self.assertEqual(grupos, [{"nome": "PEUGEOT 208, 2008", "anos": "2015 a 2018",
                                   "detalhes": [("1.6 Flex", "2015 a 2016"), ("1.2", "")]}])

    def test_clique_na_peca(self):
        linhas = ["Jeep - Compass 2017 a 2025"]
        self.assertIsNotNone(imagem.ponto_na_foto(foto(), 600, 400, linhas))
        self.assertIsNone(imagem.ponto_na_foto(foto(), 5, 1190, linhas))


if __name__ == "__main__":
    unittest.main()
