import unittest

from PIL import Image, ImageDraw

import sobras
from sobras import apagar_pedaco, apagar_soltos_na_borda, limpar


def foto(*caixas):
    """Foto transparente de 400x300 com um retângulo opaco em cada caixa."""
    imagem = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    for caixa in caixas:
        ImageDraw.Draw(imagem).rectangle(caixa, fill=(10, 10, 10, 255))
    return imagem


def opaco(imagem, x, y):
    return imagem.getpixel((x, y))[3] > 0


PECA = (100, 80, 300, 180)
FOLHA = (0, 250, 40, 299)  # pequena, encostada na borda
SOLTO = (340, 40, 360, 60)  # pequeno, no meio


class TestSobras(unittest.TestCase):
    def test_automatica_tira_so_o_solto_da_borda(self):
        limpa = apagar_soltos_na_borda(foto(PECA, FOLHA, SOLTO))
        self.assertFalse(opaco(limpa, 20, 270))
        self.assertTrue(opaco(limpa, 200, 100))
        self.assertTrue(opaco(limpa, 350, 50))

    def test_automatica_mantem_peca_grande_de_kit(self):
        limpa = apagar_soltos_na_borda(foto((0, 20, 180, 140), (200, 150, 390, 280)))
        self.assertTrue(opaco(limpa, 50, 50))
        self.assertTrue(opaco(limpa, 300, 200))

    def test_clique_apaga_o_pedaco(self):
        limpa = apagar_pedaco(foto(PECA, SOLTO), 366, 50)  # um pouco ao lado
        self.assertFalse(opaco(limpa, 350, 50))
        self.assertTrue(opaco(limpa, 200, 100))

    def test_clique_no_vazio_ou_na_unica_peca(self):
        self.assertIsNone(apagar_pedaco(foto(PECA, SOLTO), 30, 30))
        self.assertIsNone(apagar_pedaco(foto(PECA), 200, 100))

    def test_clique_tambem_leva_os_pontinhos(self):
        cisco = (5, 5, 6, 6)
        limpa = apagar_pedaco(foto(PECA, SOLTO, cisco), 350, 50)
        self.assertEqual(limpa.getchannel("A").getbbox(), (100, 80, 301, 181))

    def test_desligar_a_automatica(self):
        self.assertTrue(opaco(limpar(foto(PECA, FOLHA), automatico=False), 20, 270))


class TestAreaApagada(unittest.TestCase):
    def test_clique_restaura_a_parte_inteira_e_ignora_o_fundo(self):
        foto = Image.new("RGBA", (200, 200), "white")
        foto.paste((90, 90, 90, 255), (40, 40, 160, 160))
        falha = foto.copy()
        alfa = Image.new("L", foto.size, 0)
        alfa.paste(255, (100, 40, 160, 160))  # a metade esquerda sumiu
        falha.putalpha(alfa)
        nova = sobras.pintar(falha, foto, [("area", 0, [(0.35, 0.5)])])
        self.assertEqual(nova.getpixel((50, 100))[3], 255)
        self.assertEqual(nova.getpixel((10, 10))[3], 0)
        self.assertIsNone(sobras.area_apagada(foto, falha, 0.03, 0.03))


if __name__ == "__main__":
    unittest.main()
