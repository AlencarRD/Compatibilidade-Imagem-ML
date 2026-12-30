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
            (x, y, _, _), _, _ = detalhes.planejar(self.peca, detalhes.LAYOUTS[n])
            self.assertEqual(pronta.getpixel((x + 8, y + 8)), detalhes.VERMELHO)  # caixa "DETALHES"
            lugares = detalhes.LAYOUTS[n]
            cores = {pronta.getpixel((x, y)) for x, y, _ in lugares}
            self.assertEqual(cores, {m["foto"].getpixel((0, 0))[:3] for m in marcas[:n]})

    def test_cada_detalhe_vai_para_o_lugar_mais_perto(self):
        pronta = detalhes.montar(self.peca, [marca(0.9, 0.9, (0, 200, 0, 255)),
                                             marca(0.1, 0.9, (0, 0, 200, 255))])
        self.assertEqual(pronta.getpixel((300, 945)), (0, 0, 200))
        self.assertEqual(pronta.getpixel((900, 945)), (0, 200, 0))

    def test_nada_fica_em_cima_de_nada(self):
        def cruza(a, b):
            return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]
        for formato in ((900, 600), (1200, 400), (400, 1000)):
            peca = Image.new("RGBA", formato, (60, 60, 60, 255))
            for n in range(5):
                lugares = detalhes.LAYOUTS[n]
                titulo, logo, (w, h, x, y) = detalhes.planejar(peca, lugares)
                parte = (x, y, x + w, y + h)
                self.assertFalse(cruza(parte, titulo), (formato, n))
                self.assertTrue(detalhes._livre_de(titulo, lugares))
                if logo:
                    caixa = (*logo, logo[0] + 270, logo[1] + detalhes._logo(1).height)
                    self.assertFalse(cruza(parte, caixa) or cruza(titulo, caixa), (formato, n))
                for cx, cy, d in lugares:
                    perto = (min(max(cx, x), x + w), min(max(cy, y), y + h))
                    self.assertGreaterEqual((perto[0] - cx) ** 2 + (perto[1] - cy) ** 2, (d / 2) ** 2)

    def test_enquadrar_nao_sai_da_foto(self):
        foto = Image.new("RGBA", (600, 400))
        self.assertEqual(detalhes.enquadrar(foto, 0.5, 0.5, 1), (100, 0, 500, 400))
        self.assertEqual(detalhes.enquadrar(foto, 0, 1, 2), (0, 200, 200, 400))


if __name__ == "__main__":
    unittest.main()
