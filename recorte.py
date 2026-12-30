"""Tira o fundo da foto e deixa só a peça (rembg, roda no próprio computador).

Ele só apaga o que está em volta: a peça não é redesenhada. Em foto de fundo
branco, as partes que o modelo deixa apagadas são recuperadas pela cor.
Usa a placa de vídeo quando dá; senão, o processador.
"""
import logging
import os
import threading
from pathlib import Path

# O modelo de recorte fica dentro da pasta do programa.
os.environ.setdefault("U2NET_HOME", str(Path(__file__).with_name("modelos")))

import imagem

MODELO = "isnet-general-use"

_sessao = None
_prontas = {}
_trava = threading.Lock()


def _carregar():
    """Carrega o recortador e o modelo (só na primeira vez)."""
    global _sessao
    if _sessao is None:
        from rembg import new_session

        _sessao = new_session(MODELO)
        _usar_placa(_sessao)
    return _sessao


def _usar_placa(sessao):
    """Passa o recorte para a placa de vídeo, se o computador permitir (DirectML).

    Entre duas placas, pede a mais forte. Se algo falhar, fica no processador.
    """
    try:
        import onnxruntime

        if "DmlExecutionProvider" not in onnxruntime.get_available_providers():
            return
        sessao.inner_session.set_providers(
            ["DmlExecutionProvider", "CPUExecutionProvider"],
            [{"performance_preference": "high_performance", "device_filter": "gpu"}, {}])
    except Exception:
        logging.exception("Não consegui usar a placa de vídeo; sigo no processador")
        sessao.inner_session.set_providers(["CPUExecutionProvider"])


def _remover_fundo(foto):
    """Roda o modelo. Se a placa falhar no meio, repete no processador."""
    from rembg import remove

    sessao = _carregar()
    try:
        return remove(foto, session=sessao)
    except Exception:
        interna = sessao.inner_session
        if "DmlExecutionProvider" not in interna.get_providers():
            raise
        logging.exception("A placa de vídeo falhou; passo a usar o processador")
        interna.set_providers(["CPUExecutionProvider"])
        return remove(foto, session=sessao)


def preparar():
    """Adianta o carregamento, para a primeira foto não demorar."""
    from PIL import Image

    with _trava:
        # Um recorte pequeno de aquecimento: na placa, o primeiro é o mais lento.
        _remover_fundo(Image.new("RGBA", (64, 64), "white"))


def pronta(caminho):
    """Devolve o recorte se essa foto já foi recortada, senão None."""
    return _prontas.get(caminho)


# Em foto de fundo branco, a peça é separada do fundo pela borda nítida.
ESCURO = 215  # 0 = preto, 255 = branco; acima disso é tratado como fundo
BORDA = 6  # mudança de tom por ponto; sombra esfumada fica bem abaixo disso


def _fundo_branco(foto):
    """A maior parte da moldura da foto é branca?"""
    import numpy as np

    cinza = np.asarray(foto.convert("L"))
    moldura = np.concatenate([cinza[0], cinza[-1], cinza[:, 0], cinza[:, -1]])
    return (moldura > 240).mean() > 0.9


def recuperar(foto, recortada):
    """Devolve à peça as partes que o recortador deixou apagadas.

    Só age em foto de fundo branco, e nunca apaga nada: apenas torna sólido o que
    está dentro das bordas e ligado ao que o recortador já reconheceu como peça.
    """
    import numpy as np
    from PIL import Image
    from scipy import ndimage

    if not _fundo_branco(foto):
        return recortada
    alfa = np.array(recortada.getchannel("A"))
    cinza = np.asarray(foto.convert("L"), dtype=float)
    # O fundo é o que se alcança pela moldura sem atravessar uma borda nítida.
    # Assim a sombra no chão, que se desfaz aos poucos, continua sendo fundo.
    lisos, _ = ndimage.label(np.hypot(*np.gradient(cinza)) < BORDA)
    moldura = np.unique(np.concatenate(
        [lisos[0], lisos[-1], lisos[:, 0], lisos[:, -1]]))
    fundo = np.isin(lisos, moldura[moldura > 0])
    dentro = ~fundo & (cinza < ESCURO)
    rotulos, _ = ndimage.label(ndimage.binary_opening(dentro, iterations=2))
    da_peca = np.unique(rotulos[alfa > 200])
    voltar = np.isin(rotulos, da_peca[da_peca > 0])
    # A abertura come 2 pontos da borda: devolve, sem passar do que é peça.
    voltar = ndimage.binary_dilation(voltar, iterations=2) & dentro
    if not voltar.any():
        return recortada
    # Usa as cores da foto original: o recortador escurece o que deixa transparente.
    cores = np.array(foto.convert("RGB"))
    resto = np.array(recortada.convert("RGB"))
    cores = np.where(voltar[..., None], cores, resto)
    nova = Image.fromarray(cores).convert("RGBA")
    nova.putalpha(Image.fromarray(np.where(voltar, 255, alfa).astype("uint8")))
    return nova


def recortar(caminho):
    """Abre a foto e devolve só a peça, com o resto transparente."""
    with _trava:
        if caminho not in _prontas:
            foto = imagem.abrir_foto(caminho)
            # Foto que já veio recortada (PNG transparente) fica como está.
            if foto.getchannel("A").getextrema()[0] == 255:
                foto = recuperar(foto, _remover_fundo(foto).convert("RGBA"))
            _prontas[caminho] = foto
        return _prontas[caminho]
