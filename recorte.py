"""Tira o fundo da foto e deixa só a peça (rembg, roda no próprio computador).

Ele só apaga o que está em volta: a peça não é redesenhada.
"""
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


def pronta(caminho):
    """Devolve o recorte se essa foto já foi recortada, senão None."""
    return _prontas.get(caminho)


def recortar(caminho):
    """Abre a foto e devolve só a peça, com o resto transparente."""
    global _sessao
    with _trava:
        if caminho not in _prontas:
            foto = imagem.abrir_foto(caminho)
            # Foto que já veio recortada (PNG transparente) fica como está.
            if foto.getchannel("A").getextrema()[0] == 255:
                from rembg import new_session, remove

                if _sessao is None:
                    _sessao = new_session(MODELO)
                foto = remove(foto, session=_sessao).convert("RGBA")
            _prontas[caminho] = foto
        return _prontas[caminho]
