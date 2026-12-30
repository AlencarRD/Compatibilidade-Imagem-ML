from unittest import mock
import types
import sys
import unittest

from PIL import Image, ImageDraw

import recorte


def cena(fundo):
    """Peça cinza, e o recorte que "esqueceu" a metade de cima dela."""
    foto = Image.new("RGBA", (200, 200), fundo)
    ImageDraw.Draw(foto).rectangle((50, 50, 149, 149), fill=(110, 110, 110, 255))
    recortada = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(recortada).rectangle((50, 100, 149, 149), fill=(110, 110, 110, 255))
    return foto, recortada


class TestRecuperar(unittest.TestCase):
    def test_fundo_branco_devolve_a_parte_apagada(self):
        nova = recorte.recuperar(*cena("white"))
        self.assertEqual(nova.getpixel((100, 60)), (110, 110, 110, 255))
        self.assertEqual(nova.getpixel((10, 10))[3], 0)

    def test_sombra_esfumada_nao_vira_peca(self):
        foto, recortada = cena("white")
        desenho = ImageDraw.Draw(foto)
        for i in range(40):  # sombra que escurece aos poucos abaixo da peça
            tom = 255 - (20 - abs(20 - i)) * 4
            desenho.line((50, 150 + i, 149, 150 + i), fill=(tom, tom, tom, 255))
        nova = recorte.recuperar(foto, recortada)
        self.assertEqual(nova.getpixel((100, 170))[3], 0)
        self.assertEqual(nova.getpixel((100, 60))[3], 255)

    def test_fundo_colorido_nao_muda(self):
        foto, recortada = cena((20, 60, 200, 255))
        self.assertIs(recorte.recuperar(foto, recortada), recortada)


class Placa(unittest.TestCase):
    def test_se_a_placa_falhar_usa_o_processador(self):
        usados = ["DmlExecutionProvider", "CPUExecutionProvider"]

        class Interna:
            def get_providers(self):
                return list(usados)

            def set_providers(self, novos):
                usados[:] = novos

        def remove(foto, session):
            if "DmlExecutionProvider" in usados:
                raise RuntimeError("placa falhou")
            return "recortada"

        sessao = types.SimpleNamespace(inner_session=Interna())
        with mock.patch.object(recorte, "_sessao", sessao), \
                mock.patch.dict(sys.modules, {"rembg": types.SimpleNamespace(remove=remove)}), \
                self.assertLogs(level="ERROR"):
            self.assertEqual(recorte._remover_fundo(None), "recortada")
        self.assertEqual(usados, ["CPUExecutionProvider"])


if __name__ == "__main__":
    unittest.main()
