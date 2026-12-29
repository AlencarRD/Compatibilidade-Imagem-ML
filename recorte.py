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


def _carregar():
    """Carrega o recortador e o modelo (só na primeira vez)."""
    global _sessao
    if _sessao is None:
        from rembg import new_session

        _sessao = new_session(MODELO)
    return _sessao


def preparar():
    """Adianta o carregamento, para a primeira foto não demorar."""
    with _trava:
        _carregar()


def pronta(caminho):
    """Devolve o recorte se essa foto já foi recortada, senão None."""
    return _prontas.get(caminho)


def recortar(caminho):
    """Abre a foto e devolve só a peça, com o resto transparente."""
    with _trava:
        if caminho not in _prontas:
            foto = imagem.abrir_foto(caminho)
            # Foto que já veio recortada (PNG transparente) fica como está.
            if foto.getchannel("A").getextrema()[0] == 255:
                sessao = _carregar()
                from rembg import remove

                foto = remove(foto, session=sessao).convert("RGBA")
            _prontas[caminho] = foto
        return _prontas[caminho]
