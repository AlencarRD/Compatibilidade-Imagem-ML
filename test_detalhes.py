import unittest

from PIL import Image

import detalhes
import imagem


def marca(x, y, cor):
    return {"x": x, "y": y, "raio": 0.06, "cx": 0.5, "cy": 0.5, "zoom": 1,
            "foto": Image.new("RGBA", (600, 400), cor)}


class Detalhes(unittest.TestCase):
    def setUp(self):
        self.peca = Image.new("RGBA", (900, 600), (60, 60, 60, 255))

    def test_de_nenhum_a_quatro(self):
        marcas = [marca(0.2, 0.2, (0, 200, 0, 255)), marca(0.2, 0.8, (0, 0, 200, 255)),
                  marca(0.8, 0.8, (200, 200, 0, 255)), marca(0.5, 0.5, (0, 200, 200, 255))]
        for n in range(5):
            pronta = detalhes.montar(self.peca, marcas[:n])
            self.assertEqual(pronta.size, (imagem.TAMANHO, imagem.TAMANHO))
            self.assertEqual(pronta.getpixel((680, 60)), detalhes.VERMELHO)  # caixa "DETALHES"
            lugares = detalhes.LAYOUTS[n]
            cores = {pronta.getpixel((x, y)) for x, y, _ in lugares}
            self.assertEqual(cores, {m["foto"].getpixel((0, 0))[:3] for m in marcas[:n]})

    def test_cada_detalhe_vai_para_o_lugar_mais_perto(self):
        pronta = detalhes.montar(self.peca, [marca(0.9, 0.9, (0, 200, 0, 255)),
                                             marca(0.1, 0.9, (0, 0, 200, 255))])
        self.assertEqual(pronta.getpixel((300, 945)), (0, 0, 200))
        self.assertEqual(pronta.getpixel((900, 945)), (0, 200, 0))

    def test_peca_grande_sem_encostar_nos_circulos(self):
        largura, altura, x, y = detalhes._posicao_da_peca(self.peca, detalhes.LAYOUTS[3])
        self.assertGreater(largura, 500)
        for cx, cy, d in detalhes.LAYOUTS[3]:
            perto = (min(max(cx, x), x + largura), min(max(cy, y), y + altura))
            self.assertGreaterEqual((perto[0] - cx) ** 2 + (perto[1] - cy) ** 2, (d / 2) ** 2)

    def test_enquadrar_nao_sai_da_foto(self):
        foto = Image.new("RGBA", (600, 400))
        self.assertEqual(detalhes.enquadrar(foto, 0.5, 0.5, 1), (100, 0, 500, 400))
        self.assertEqual(detalhes.enquadrar(foto, 0, 1, 2), (0, 200, 200, 400))


if __name__ == "__main__":
    unittest.main()
