import unittest
from unittest import mock

from PIL import Image

import detalhes
import imagem
import servidor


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
            pronta = detalhes.montar(self.peca, marcas[:n], True)
            self.assertEqual(pronta.size, (imagem.TAMANHO, imagem.TAMANHO))
            (x, y, _, _), _ = detalhes.planejar(self.peca, detalhes.LAYOUTS[n], True)
            self.assertEqual(pronta.getpixel((x + 8, y + 8)), detalhes.VERMELHO)  # caixa "DETALHES"
            cores = {pronta.getpixel((x, y)) for x, y, _ in detalhes.LAYOUTS[n]}
            self.assertEqual(cores, {m["foto"].getpixel((0, 0))[:3] for m in marcas[:n]})

    def test_sem_o_texto_nao_ha_caixa_vermelha(self):
        cores = detalhes.montar(self.peca, []).getcolors(imagem.TAMANHO ** 2)
        self.assertNotIn(detalhes.VERMELHO, [cor for _, cor in cores])

    def test_cada_detalhe_vai_para_o_lugar_mais_perto(self):
        pronta = detalhes.montar(self.peca, [marca(0.9, 0.9, (0, 200, 0, 255)),
                                             marca(0.1, 0.9, (0, 0, 200, 255))])
        self.assertEqual(pronta.getpixel((300, 945)), (0, 0, 200))
        self.assertEqual(pronta.getpixel((900, 945)), (0, 200, 0))

    def test_nada_fica_em_cima_de_nada(self):
        logo, (lx, ly) = imagem.logo()
        caixa_logo = (lx, ly, lx + logo.width, ly + logo.height)
        for formato in ((900, 600), (1200, 400), (400, 1000)):
            peca = Image.new("RGBA", formato, (60, 60, 60, 255))
            for n in range(5):
                for texto in (False, True):
                    lugares = detalhes.LAYOUTS[n]
                    titulo, (w, h, x, y) = detalhes.planejar(peca, lugares, texto)
                    parte = (x, y, x + w, y + h)
                    self.assertFalse(detalhes._cruzam(parte, caixa_logo), (formato, n))
                    self.assertEqual(titulo is not None, texto)
                    if titulo:
                        self.assertFalse(detalhes._cruzam(parte, titulo), (formato, n))
                        self.assertFalse(detalhes._cruzam(titulo, caixa_logo), (formato, n))
                        self.assertTrue(detalhes._livre_de(titulo, lugares))
                    for cx, cy, d in lugares:
                        perto = (min(max(cx, x), x + w), min(max(cy, y), y + h))
                        self.assertGreaterEqual((perto[0] - cx) ** 2 + (perto[1] - cy) ** 2, (d / 2) ** 2)

    def test_clique_na_imagem_pronta_vira_ponto_da_foto(self):
        for n, texto in ((0, False), (2, True)):
            _, (w, h, x, y) = detalhes.planejar(self.peca, detalhes.LAYOUTS[n], texto)
            px, py = detalhes.ponto_na_foto(self.peca, x + w / 2, y + h / 2, n, texto)
            self.assertAlmostEqual(px, 450, delta=3)
            self.assertAlmostEqual(py, 300, delta=3)
        self.assertIsNone(detalhes.ponto_na_foto(self.peca, 5, 5, 0))

    def test_clicar_numa_sobra_apaga_ela(self):
        foto = Image.new("RGBA", (900, 600), (0, 0, 0, 0))
        foto.paste((60, 60, 60, 255), (100, 100, 600, 500))
        foto.paste((200, 0, 0, 255), (750, 250, 820, 320))  # sobra solta
        _, (w, h, x, y) = detalhes.planejar(foto.crop(imagem.caixa_util(foto)), [])
        caixa = imagem.caixa_util(foto)
        clique = [(x + (785 - caixa[0]) * w / (caixa[2] - caixa[0])) / imagem.TAMANHO,
                  (y + (285 - caixa[1]) * h / (caixa[3] - caixa[1])) / imagem.TAMANHO]
        with mock.patch.object(servidor, "_foto", return_value="x"), \
                mock.patch.object(servidor.recorte, "recortar", return_value=foto), \
                mock.patch.object(servidor.sobras, "limpar", side_effect=lambda p, *a: p):
            resposta = servidor.previa_detalhes({"id": "x", "clique": clique})
        self.assertEqual(len(resposta["cliques"]), 1)

    def test_enquadrar_nao_sai_da_foto(self):
        foto = Image.new("RGBA", (600, 400))
        self.assertEqual(detalhes.enquadrar(foto, 0.5, 0.5, 1), (100, 0, 500, 400))
        self.assertEqual(detalhes.enquadrar(foto, 0, 1, 2), (0, 200, 200, 400))


if __name__ == "__main__":
    unittest.main()
