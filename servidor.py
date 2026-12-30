"""Página para os outros computadores da rede. O processamento é feito aqui.

Sem o arquivo senha.txt a página só abre neste computador. Com ele, abre para a
rede interna e pede a senha. Abra com o arquivo abrir_pagina.bat.
"""
import base64
import hashlib
import hmac
import io
import ipaddress
import json
import logging
import re
import socket
import threading
import time
import uuid
from datetime import date, datetime, timedelta
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

from PIL import Image

import baixar_fipe
import banco
import conferir
import detalhes
import imagem
import lista
import recorte
import sobras
import titulo

PASTA = Path(__file__).parent
PORTA = 8750
ARQUIVO_SENHA = PASTA / "senha.txt"
PAGINA = PASTA / "pagina.html"
MARCA = PASTA / "marca"  # logo, folha e roda usadas pela página
ENVIADAS = PASTA / "web_enviadas"  # fotos recebidas, apagadas depois de um dia
PRONTAS = PASTA / "web_prontas"  # imagens prontas, guardadas 1 dia útil
ACESSOS = PASTA / "acessos.log"  # para descobrir por que um computador não entra
MAXIMO = 30 * 1024 * 1024
FORMATOS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "BMP": ".bmp"}


_trabalho = threading.Lock()  # uma imagem por vez


@lru_cache(maxsize=1)
def publicada():
    """(página, versão) como estavam quando o servidor ligou.

    Assim uma alteração nos arquivos só chega aos outros ao reiniciar, e a página
    deles percebe pela versão que há novidade.
    """
    pagina = PAGINA.read_bytes()
    marca = hashlib.sha256(pagina)
    for arquivo in sorted(PASTA.glob("*.py")):
        if not arquivo.name.startswith("test_"):
            marca.update(arquivo.read_bytes())
    return pagina, marca.hexdigest()[:12]


class Recusado(Exception):
    """Pedido que não dá para atender; a mensagem aparece na página."""


def senha():
    if ARQUIVO_SENHA.exists():
        return ARQUIVO_SENHA.read_text(encoding="utf-8-sig").strip()
    return ""


def vale_ate(feita_em):
    """Último dia em que a imagem fica guardada: o próximo dia útil."""
    dia = feita_em + timedelta(days=1)
    while dia.weekday() >= 5:  # sábado e domingo
        dia += timedelta(days=1)
    return dia


def limpar_vencidas(hoje=None):
    """Apaga só o que a página criou: imagens vencidas e fotos enviadas antigas."""
    hoje = hoje or date.today()
    for arquivo in PRONTAS.glob("*.jpg"):
        try:
            feita_em = datetime.strptime(arquivo.name[:10], "%Y-%m-%d").date()
        except ValueError:
            continue  # não foi a página que criou
        if hoje > vale_ate(feita_em):
            arquivo.unlink(missing_ok=True)
            arquivo.with_suffix(".txt").unlink(missing_ok=True)  # o título dela
    for arquivo in ENVIADAS.glob("*"):
        if time.time() - arquivo.stat().st_mtime > 24 * 3600:
            arquivo.unlink(missing_ok=True)


def _foto(identificador):
    if re.fullmatch(r"[0-9a-f]{32}", str(identificador)):
        for arquivo in ENVIADAS.glob(f"{identificador}.*"):
            return str(arquivo)
    raise Recusado("A foto não está mais no servidor. Envie de novo.")


def receber(dados):
    try:
        with Image.open(io.BytesIO(dados)) as foto:
            extensao = FORMATOS[foto.format]
            foto.verify()
    except Exception as erro:
        raise Recusado("Esse arquivo não é uma foto (use JPG, PNG, WEBP ou BMP).") from erro
    ENVIADAS.mkdir(exist_ok=True)
    identificador = uuid.uuid4().hex
    (ENVIADAS / (identificador + extensao)).write_bytes(dados)
    return {"id": identificador}


def ler(pedido):
    texto_lista = str(pedido.get("lista", "")).strip()
    if texto_lista:
        linhas, ignoradas = lista.resumir(texto_lista, bool(pedido.get("motor", True)))
    else:
        linhas, ignoradas = titulo.extrair(str(pedido.get("titulo", ""))), []
    return {"linhas": linhas, "ignoradas": ignoradas}


def _linhas(pedido):
    return [str(l).strip() for l in pedido.get("linhas", []) if str(l).strip()][:30]


def _tracos(pedido):
    """Pinceladas do pedido, já conferidas."""
    return [("area" if apagar == "area" else bool(apagar), min(max(float(raio), 0), 0.2),
             [(float(x), float(y)) for x, y in pontos[:2000]])
            for apagar, raio, pontos in pedido.get("tracos", [])[:300] if pontos]


def _png(figura):
    saida = io.BytesIO()
    figura.save(saida, "PNG")
    return base64.b64encode(saida.getvalue()).decode()


def _parte(original, peca, x, y, tamanho):
    """Só a parte que o clique restaura, como PNG ("" se não há nada ali)."""
    area = sobras.area_apagada(original, peca, x, y)
    if area is None:
        return ""
    parte = Image.new("RGBA", original.size, (0, 0, 0, 0))
    parte.paste(original, (0, 0), area)
    return _png(parte.resize(tamanho, Image.LANCZOS))


def _abrir_recorte(pedido):
    caminho = _foto(pedido.get("id"))
    cliques = [(int(x), int(y)) for x, y in pedido.get("cliques", [])]
    with _trabalho:
        original = imagem.abrir_foto(caminho)
        peca = sobras.limpar(recorte.recortar(caminho), bool(pedido.get("limpar", True)), cliques)
    return original, peca


def _menor(figura):
    figura = figura.copy()
    figura.thumbnail((1400, 1400))
    return figura


def recorte_para_pincel(pedido):
    """A foto original e o recorte atual (sem pinceladas), no mesmo tamanho."""
    original, peca = _abrir_recorte(pedido)
    menor = _menor(original)
    areas = [_parte(original, peca, *pontos[0], menor.size)
             for modo, _, pontos in _tracos(pedido) if modo == "area"]
    return {"original": base64.b64encode(_jpeg(menor, 90)).decode(),
            "recorte": _png(peca.resize(menor.size, Image.LANCZOS)), "areas": areas}


def regiao(pedido):
    """O que um clique em "restaurar" traria de volta."""
    original, peca = _abrir_recorte(pedido)
    x, y = (float(v) for v in pedido.get("ponto", (-1, -1)))
    return {"area": _parte(original, peca, x, y, _menor(original).size)}


def montar(pedido):
    """Devolve (imagens prontas, cliques que valem)."""
    caminho = _foto(pedido.get("id"))
    formato = pedido.get("formato") if pedido.get("formato") in imagem.FORMATOS else "auto"
    cliques = [(int(x), int(y)) for x, y in pedido.get("cliques", [])]
    linhas = _linhas(pedido)
    if not pedido.get("tirar", True):
        return imagem.montar_paginas(imagem.abrir_foto(caminho), linhas, formato), cliques
    peca = sobras.limpar(recorte.recortar(caminho), bool(pedido.get("limpar", True)), cliques)
    tracos = _tracos(pedido)
    if tracos:
        peca = sobras.pintar(peca, imagem.abrir_foto(caminho), tracos)
    clique = pedido.get("clique")  # posição na primeira imagem, de 0 a 1
    if clique and not tracos:  # depois do pincel, apaga-se com o pincel
        ponto = imagem.ponto_na_foto(peca, float(clique[0]) * imagem.TAMANHO,
                                     float(clique[1]) * imagem.TAMANHO, linhas, formato)
        nova = sobras.apagar_pedaco(peca, *ponto) if ponto else None
        if nova is not None:
            peca, cliques = nova, [*cliques, ponto]
    return imagem.montar_paginas(peca, linhas, formato), cliques


def _jpeg(pronta, qualidade):
    saida = io.BytesIO()
    pronta.convert("RGB").save(saida, "JPEG", quality=qualidade)
    return saida.getvalue()


def previa(pedido):
    with _trabalho:
        paginas, cliques = montar(pedido)
    avisos, corrigidas, sem_base = conferir.tudo(
        _linhas(pedido), str(pedido.get("titulo", "")), str(pedido.get("lista", "")))
    imagens = [base64.b64encode(_jpeg(p, 85)).decode() for p in paginas]
    return {"imagem": imagens[0], "imagens": imagens, "cliques": cliques,
            "avisos": avisos, "corrigidas": corrigidas, "sem_base": sem_base}


def salvar(pedido):
    linhas = _linhas(pedido)
    if not linhas:
        raise Recusado("Não há compatibilidades nesta foto.")
    nome = re.sub(r"[^\w -]", "", str(pedido.get("nome", ""))).strip()[:60] or "foto"
    with _trabalho:
        paginas, _ = montar(pedido)
        PRONTAS.mkdir(exist_ok=True)
        arquivos = []
        for numero, pronta in enumerate(paginas, 1):
            parte = f"_{numero}de{len(paginas)}" if len(paginas) > 1 else ""
            arquivo = PRONTAS / f"{date.today()}_{nome}{parte}_{uuid.uuid4().hex[:6]}.jpg"
            arquivo.write_bytes(_jpeg(pronta, 95))
            titulo_dela = str(pedido.get("titulo", "")).strip()[:200]
            if titulo_dela:  # só para aparecer no histórico; o nome do arquivo não muda
                arquivo.with_suffix(".txt").write_text(titulo_dela, encoding="utf-8")
            arquivos.append(arquivo.name)
        banco.anotar_nao_reconhecido(str(pedido.get("titulo", "")))
        novos = banco.aprender(linhas)
    return {"arquivo": arquivos[0], "arquivos": arquivos, "novos": novos}


def _imagem_de_detalhes(pedido):
    """Monta a imagem da aba "Edição" e devolve (imagem, cliques que valem)."""
    caminho = _foto(pedido.get("id"))
    marcas = []
    for m in pedido.get("marcas", [])[:detalhes.MAXIMO]:
        numero = lambda nome, padrao: min(max(float(m.get(nome, padrao)), 0), 6)
        marcas.append({"x": numero("x", 0.5), "y": numero("y", 0.5), "raio": numero("raio", 0.06),
                       "cx": numero("cx", 0.5), "cy": numero("cy", 0.5), "zoom": numero("zoom", 1),
                       "foto": imagem.abrir_foto(_foto(m.get("foto")))})
    texto = bool(pedido.get("texto"))
    cliques = [(int(x), int(y)) for x, y in pedido.get("cliques", [])]
    if pedido.get("tirar", True):
        peca = sobras.limpar(recorte.recortar(caminho), True, cliques)
        tracos = _tracos(pedido)  # o que foi restaurado na aba de compatibilidade
        if tracos:
            peca = sobras.pintar(peca, imagem.abrir_foto(caminho), tracos)
        clique = pedido.get("clique")  # posição na imagem pronta, de 0 a 1
        if clique and not tracos:  # depois do pincel, apaga-se com o pincel
            ponto = detalhes.ponto_na_foto(peca, float(clique[0]) * imagem.TAMANHO,
                                           float(clique[1]) * imagem.TAMANHO, len(marcas), texto)
            nova = sobras.apagar_pedaco(peca, *ponto) if ponto else None
            if nova is not None:
                peca, cliques = nova, [*cliques, ponto]
    else:
        peca = imagem.abrir_foto(caminho)
    return detalhes.montar(peca, marcas, texto), cliques


def previa_detalhes(pedido):
    with _trabalho:
        pronta, cliques = _imagem_de_detalhes(pedido)
    return {"imagem": base64.b64encode(_jpeg(pronta, 85)).decode(), "cliques": cliques}


def salvar_detalhes(pedido):
    nome = re.sub(r"[^\w -]", "", str(pedido.get("nome", ""))).strip()[:60] or "foto"
    with _trabalho:
        pronta, _ = _imagem_de_detalhes(pedido)
        PRONTAS.mkdir(exist_ok=True)
        arquivo = PRONTAS / f"{date.today()}_{nome}_edicao_{uuid.uuid4().hex[:6]}.jpg"
        arquivo.write_bytes(_jpeg(pronta, 95))
        dela = str(pedido.get("nome", "")).strip()[:200] or "foto"
        arquivo.with_suffix(".txt").write_text(f"{dela} (edição)", encoding="utf-8")
    return {"arquivo": arquivo.name}


def prontas():
    nomes = sorted((a.name for a in PRONTAS.glob("*.jpg")), reverse=True)
    titulos = {}
    for nome in nomes:
        try:
            titulos[nome] = (PRONTAS / nome).with_suffix(".txt").read_text(encoding="utf-8")
        except OSError:
            pass  # imagem sem título: a lista mostra o nome do arquivo
    return {"arquivos": nomes, "titulos": titulos}


class Atendente(BaseHTTPRequestHandler):
    timeout = 60

    def log_message(self, formato, *args):
        # Sem janela (pythonw) não há onde escrever: vai para um arquivo.
        # Anota hora, computador, pedido e resposta. Nunca a senha.
        if "/api/versao" in str(args[:1]):
            return
        try:
            with ACESSOS.open("a", encoding="utf-8") as arquivo:
                arquivo.write(f"{datetime.now():%d/%m %H:%M:%S} {self.client_address[0]} "
                              f"{formato % args}\n")
        except OSError:
            pass

    def _responder(self, codigo, corpo, tipo="application/json; charset=utf-8", extras=()):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for chave, valor in extras:
            self.send_header(chave, valor)
        self.end_headers()
        self.wfile.write(corpo)

    def _liberado(self):
        endereco = ipaddress.ip_address(self.client_address[0])
        if not (endereco.is_private or endereco.is_loopback):
            self._responder(403, {"erro": "Somente a rede interna."})
            return False
        certa = senha()
        if not certa:
            if endereco.is_loopback:
                return True
            self._responder(403, {"erro": "Sem senha definida."})
            return False
        try:
            tipo, valor = self.headers.get("Authorization", "").split(" ", 1)
            digitada = base64.b64decode(valor).decode("utf-8").split(":", 1)[1]
        except (ValueError, IndexError):
            tipo, digitada = "", ""
        if tipo == "Basic" and hmac.compare_digest(digitada.encode(), certa.encode()):
            return True
        if tipo:
            time.sleep(1)  # atrasa quem fica tentando adivinhar
        self._responder(401, {"erro": "Senha necessária."},
                        extras=[("WWW-Authenticate", 'Basic realm="Fotos", charset="UTF-8"')])
        return False

    def do_GET(self):
        if not self._liberado():
            return
        if self.path == "/":
            self._responder(200, publicada()[0], "text/html; charset=utf-8")
        elif self.path == "/api/inicio":
            self._responder(200, {"fundos": [],  # páginas abertas antes da mudança ainda leem esta chave
                                  **prontas()})
        elif self.path == "/api/versao":
            self._responder(200, {"versao": publicada()[1]})
        elif self.path.startswith("/marca/"):
            nome = self.path[len("/marca/"):]
            arquivo = next((a for a in MARCA.glob("*.png") if a.name == nome), None)
            if arquivo is None:
                self._responder(404, {"erro": "Imagem não encontrada."})
            else:
                self._responder(200, arquivo.read_bytes(), "image/png")
        elif self.path.startswith("/pronta/"):
            nome = unquote(self.path[len("/pronta/"):])
            arquivo = next((a for a in PRONTAS.glob("*.jpg") if a.name == nome), None)
            if arquivo is None:
                self._responder(404, {"erro": "Imagem não encontrada."})
            else:
                self._responder(200, arquivo.read_bytes(), "image/jpeg", [(
                    "Content-Disposition",
                    f"attachment; filename*=UTF-8''{quote(arquivo.name[11:])}")])
        else:
            self._responder(404, {"erro": "Não existe."})

    def do_POST(self):
        if not self._liberado():
            return
        try:
            # Só a própria página manda este cabeçalho; outros sites não conseguem.
            if self.headers.get("X-Pagina") != "1":
                raise Recusado("Pedido recusado.")
            tamanho = int(self.headers.get("Content-Length", 0))
            if not 0 < tamanho <= MAXIMO:
                raise Recusado("Arquivo vazio ou grande demais (máximo 30 MB).")
            corpo = self.rfile.read(tamanho)
            if self.path == "/api/foto":
                resposta = receber(corpo)
            else:
                acao = {"/api/ler": ler, "/api/previa": previa,
                        "/api/salvar": salvar, "/api/recorte": recorte_para_pincel,
                        "/api/regiao": regiao,
                        "/api/detalhes": previa_detalhes,
                        "/api/detalhes/salvar": salvar_detalhes}.get(self.path)
                if acao is None:
                    raise Recusado("Não existe.")
                resposta = acao(json.loads(corpo))
            self._responder(200, resposta)
        except Recusado as erro:
            self._responder(400, {"erro": str(erro)})
        except Exception as erro:  # qualquer falha vira aviso na página
            logging.exception("Falha em %s", self.path)
            self._responder(500, {"erro": f"Não consegui: {erro}"})


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = False  # no Windows, impede abrir dois ao mesmo tempo
    daemon_threads = True


def completar_base(intervalo=2 * 3600):
    """Baixa o resto da FIPE aos poucos, conforme o limite diário libera."""
    while True:
        completo = False
        try:
            completo = baixar_fipe.baixar()
        except Exception:
            logging.exception("Falha no download da FIPE")
        conferir.carregar_base.cache_clear()  # passa a conferir as marcas novas
        if completo:
            return
        time.sleep(intervalo)


def enderecos():
    nome = socket.gethostname()
    return [f"http://{nome}:{PORTA}"] + [
        f"http://{ip}:{PORTA}" for ip in socket.gethostbyname_ex(nome)[2]
        if not ip.startswith("127.")]


def main():
    logging.basicConfig(filename=PASTA / "servidor.log", level=logging.WARNING,
                        format="%(asctime)s %(message)s")
    try:
        servidor = Servidor(("0.0.0.0" if senha() else "127.0.0.1", PORTA), Atendente)
    except OSError:
        return  # já está aberto

    def faxina():
        while True:
            try:
                limpar_vencidas()
            except OSError:
                logging.exception("Falha na limpeza")
            time.sleep(3600)

    publicada()  # guarda a versão que está indo ao ar
    threading.Thread(target=faxina, daemon=True).start()
    threading.Thread(target=completar_base, daemon=True).start()
    threading.Thread(target=recorte.preparar, daemon=True).start()
    linhas = enderecos() if senha() else [f"http://localhost:{PORTA} (só neste computador)"]
    (PASTA / "endereco.txt").write_text(
        "Endereço da página:\n" + "\n".join(linhas) + "\n", encoding="utf-8")
    servidor.serve_forever()


if __name__ == "__main__":
    main()
