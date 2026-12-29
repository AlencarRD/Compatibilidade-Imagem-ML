"""Janela do programa. Abra com o arquivo abrir.bat."""
import os
import subprocess
import threading
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from tkinterdnd2 import DND_FILES, TkinterDnD

import banco
import conferir
import imagem
import lista
import recorte
import sobras
import titulo

EXTENSOES = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
TIPOS = [("Fotos", " ".join(f"*{e}" for e in EXTENSOES)), ("Todos", "*.*")]
TAMANHO_PREVIA = 520
SEM_FUNDO = "Branco"
ARQUIVO_FUNDO = Path(__file__).with_name("fundo_escolhido.txt")


class App(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self):
        super().__init__()
        self.title("Compatibilidade nas fotos - Mercado Livre")
        self.geometry("1240x720")
        self.minsize(1100, 680)

        self.itens = []  # {"caminho", "titulo", "linhas", "quadro", "botao"}
        self.atual = None
        self._espera = None
        self._previa = None
        self._ultima_pasta = None
        self.fundos = imagem.listar_fundos()
        self.fundo = ctk.StringVar(value=self._fundo_salvo())
        self.tirar_fundo = ctk.BooleanVar(value=True)
        self.limpar_sobras = ctk.BooleanVar(value=True)
        self.mostrar_motor = ctk.BooleanVar(value=True)
        self._recortando = set()  # fotos sendo recortadas agora
        self._erros = {}  # foto -> motivo de não ter recortado
        self._aprendidos = []  # carros acrescentados ao banco no último salvar

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._criar_lista()
        self._criar_previa()
        self._criar_edicao()
        self._criar_alerta()

        self.TkdndVersion = TkinterDnD._require(self)
        self._aceitar_arrastados(self)
        # Com a janela já na tela, adianta o carregamento do recortador.
        self.after(500, self._preparar_recorte)

    def _criar_lista(self):
        quadro = ctk.CTkFrame(self)
        quadro.grid(row=0, column=0, rowspan=2, sticky="ns", padx=10, pady=10)
        ctk.CTkButton(quadro, text="Adicionar fotos",
                      command=self.adicionar).pack(padx=10, pady=(10, 5))
        ctk.CTkButton(quadro, text="Colar vários títulos",
                      command=self.colar_titulos).pack(padx=10, pady=5)
        ctk.CTkButton(quadro, text="Limpar lista", fg_color="gray40",
                      command=self.limpar).pack(padx=10, pady=5)
        ctk.CTkButton(quadro, text="Banco de carros", fg_color="gray40",
                      command=self.abrir_banco).pack(padx=10, pady=5)
        self.lista = ctk.CTkScrollableFrame(quadro, width=200)
        self.lista.pack(fill="both", expand=True, padx=5, pady=10)

    def _criar_previa(self):
        self.rotulo_previa = ctk.CTkLabel(
            self, text="Arraste as fotos para cá\nou clique em \"Adicionar fotos\".")
        self.rotulo_previa.grid(row=0, column=1, sticky="nsew")
        self.rotulo_previa.bind("<Button-1>", self._clicou_previa)

    def _criar_alerta(self):
        """Faixa embaixo da imagem com o que não bateu com a FIPE."""
        self.alerta = ctk.CTkFrame(self, fg_color="transparent")
        self.alerta.grid(row=1, column=1, sticky="ew", pady=(0, 10))
        self.texto_alerta = ctk.CTkLabel(self.alerta, text="", wraplength=520, justify="left")
        self.texto_alerta.pack()
        self.botoes_alerta = ctk.CTkFrame(self.alerta, fg_color="transparent")
        self.botao_corrigir = ctk.CTkButton(self.botoes_alerta, text="Corrigir",
                                            command=self.corrigir)
        self.botao_corrigir.pack(side="left", padx=5)
        ctk.CTkButton(self.botoes_alerta, text="Ignorar", fg_color="gray40",
                      command=self.ignorar).pack(side="left", padx=5)

    def _conferir(self, item):
        return conferir.tudo(item["linhas"], item["titulo"], item["lista"])

    def _chave(self, item):
        """O que foi ignorado: se mudar o texto, o aviso volta."""
        return (list(item["linhas"]), item["titulo"], item["lista"])

    def _pendencias(self, item):
        """Avisos da FIPE que ainda não foram corrigidos nem ignorados."""
        if item.get("ignorado") == self._chave(item):
            return []
        return self._conferir(item)[0]

    def _atualizar_alerta(self):
        if self.atual is None:
            self.texto_alerta.configure(text="")
            self.botoes_alerta.pack_forget()
            return
        item = self.itens[self.atual]
        avisos, corrigidas, sem_base = self._conferir(item)
        if item.get("ignorado") == self._chave(item):
            texto, avisos = "Avisos ignorados nesta foto.", []
        elif avisos:
            texto = "⚠ Confira:\n" + "\n".join(avisos[:3])
            if len(avisos) > 3:
                texto += f"\n... e mais {len(avisos) - 3}."
        elif sem_base:
            texto = f"Não conferido (ainda fora da base): {', '.join(sem_base)}"
        else:
            texto = "✓ Confere com a FIPE." if item["linhas"] else ""
        self.texto_alerta.configure(
            text=texto, text_color=("#b00020", "#ff8a80") if avisos else ("gray25", "gray75"))
        if avisos:
            self.botao_corrigir.configure(
                state="normal" if corrigidas != item["linhas"] else "disabled")
            self.botoes_alerta.pack(pady=(4, 0))
        else:
            self.botoes_alerta.pack_forget()

    def corrigir(self):
        self._aplicar_pendente()
        if self.atual is None:
            return
        item = self.itens[self.atual]
        item["linhas"] = self._conferir(item)[1]
        self._preencher(self.caixa_linhas, "\n".join(item["linhas"]))
        self._mostrar()

    def ignorar(self):
        self._aplicar_pendente()
        if self.atual is None:
            return
        item = self.itens[self.atual]
        item["ignorado"] = self._chave(item)
        self._atualizar_alerta()

    def _preparar_recorte(self):
        def trabalho():
            try:
                recorte.preparar()
            except Exception:
                pass  # se falhar, o aviso aparece ao recortar a primeira foto

        threading.Thread(target=trabalho, daemon=True).start()

    def _sem_previa(self, texto):
        # O CustomTkinter falha ao "esvaziar" uma imagem: trocamos o quadro inteiro.
        self.rotulo_previa.destroy()
        self._previa = None
        self.rotulo_previa = ctk.CTkLabel(self, text=texto)
        self.rotulo_previa.grid(row=0, column=1, sticky="nsew")
        self.rotulo_previa.bind("<Button-1>", self._clicou_previa)
        self._aceitar_arrastados(self.rotulo_previa)

    def _criar_edicao(self):
        quadro = ctk.CTkFrame(self, width=340)
        quadro.grid(row=0, column=2, rowspan=2, sticky="ns", padx=10, pady=10)

        ctk.CTkLabel(quadro, text="Fundo (vale para todas as fotos)").pack(
            anchor="w", padx=10, pady=(10, 2))
        ctk.CTkOptionMenu(quadro, variable=self.fundo, width=320,
                          values=[*self.fundos, SEM_FUNDO],
                          command=self._trocar_fundo).pack(padx=10)
        ctk.CTkCheckBox(quadro, text="Tirar o fundo da foto", variable=self.tirar_fundo,
                        command=self._redesenhar).pack(anchor="w", padx=10, pady=(10, 0))
        ctk.CTkCheckBox(quadro, text="Apagar sobras soltas na borda",
                        variable=self.limpar_sobras, command=self._redesenhar
                        ).pack(anchor="w", padx=10, pady=(8, 0))
        ctk.CTkLabel(quadro, text="Sobrou algo? Clique em cima, na imagem.").pack(
            anchor="w", padx=10, pady=(6, 0))
        ctk.CTkButton(quadro, text="Desfazer o último apagar", fg_color="gray40",
                      command=self.desfazer).pack(fill="x", padx=10, pady=(2, 0))

        abas = ctk.CTkTabview(quadro, width=320, height=150)
        abas.pack(padx=10, pady=(4, 0))
        aba_titulo, aba_lista = abas.add("Título"), abas.add("Lista completa")

        self.caixa_titulo = ctk.CTkTextbox(aba_titulo, width=300, height=100, wrap="word")
        self.caixa_titulo.pack(fill="both", expand=True)
        self.caixa_titulo.bind("<KeyRelease>", lambda e: self._agendar(self._leu_titulo))

        self.caixa_lista = ctk.CTkTextbox(aba_lista, width=300, height=72, wrap="none")
        self.caixa_lista.pack(fill="x")
        for evento in ("<KeyRelease>", "<<Paste>>", "<<Cut>>"):
            self.caixa_lista.bind(evento, lambda e: self._agendar(self._leu_lista))
        ctk.CTkCheckBox(aba_lista, text="Mostrar motor e versão",
                        variable=self.mostrar_motor, command=self._trocar_motor
                        ).pack(anchor="w", pady=(6, 0))

        ctk.CTkLabel(quadro, text="Compatibilidades (pode corrigir, uma por linha)").pack(
            anchor="w", padx=10, pady=(15, 2))
        self.caixa_linhas = ctk.CTkTextbox(quadro, width=320, height=100, wrap="word")
        self.caixa_linhas.pack(padx=10)
        self.caixa_linhas.bind("<KeyRelease>", lambda e: self._agendar(self._editou_linhas))

        self.aviso = ctk.CTkLabel(quadro, text="", wraplength=310, justify="left")
        self.aviso.pack(anchor="w", padx=10, pady=10)

        ctk.CTkButton(quadro, text="Salvar esta foto", command=self.salvar_atual).pack(
            fill="x", padx=10, pady=5)
        ctk.CTkButton(quadro, text="Salvar todas", command=self.salvar_todas).pack(
            fill="x", padx=10, pady=5)
        ctk.CTkButton(quadro, text="Abrir pasta das prontas", fg_color="gray40",
                      command=self.abrir_pasta).pack(fill="x", padx=10, pady=5)

    # ---------- fundo ----------
    def _fundo_salvo(self):
        if ARQUIVO_FUNDO.exists():
            nome = ARQUIVO_FUNDO.read_text(encoding="utf-8").strip()
            if nome == SEM_FUNDO or nome in self.fundos:
                return nome
        return next(iter(self.fundos), SEM_FUNDO)

    def _trocar_fundo(self, nome):
        ARQUIVO_FUNDO.write_text(nome, encoding="utf-8")
        self._redesenhar()

    def _redesenhar(self):
        if self.atual is not None:
            self._mostrar()

    # ---------- lista de fotos ----------
    def adicionar(self):
        self._incluir(filedialog.askopenfilenames(title="Escolha as fotos",
                                                  filetypes=TIPOS))

    def _aceitar_arrastados(self, componente):
        # Cada pedaço da janela precisa ser avisado de que aceita arquivos.
        componente.drop_target_register(DND_FILES)
        componente.dnd_bind("<<Drop>>", self._soltou)
        for filho in componente.winfo_children():
            self._aceitar_arrastados(filho)

    def _soltou(self, evento):
        fotos, ignorados = [], 0
        for solto in map(Path, self.tk.splitlist(evento.data)):
            arquivos = sorted(solto.iterdir()) if solto.is_dir() else [solto]
            for arquivo in arquivos:
                if arquivo.is_file() and arquivo.suffix.lower() in EXTENSOES:
                    fotos.append(str(arquivo))
                else:
                    ignorados += 1
        # Ordem de nome, para bater com "Colar vários títulos".
        fotos.sort(key=lambda c: Path(c).name.lower())
        # Só depois de soltar: assim o Explorador do Windows não fica esperando.
        self.after(10, self._incluir, fotos, ignorados)
        return evento.action

    def _incluir(self, caminhos, ignorados=0):
        for caminho in caminhos:
            nome = Path(caminho).stem
            linhas = titulo.extrair(nome)
            item = {"caminho": caminho, "titulo": nome if linhas else "",
                    "linhas": linhas, "lista": "", "ignoradas": [], "cliques": [], "cache": (None, None)}
            item["quadro"] = quadro = ctk.CTkFrame(self.lista, fg_color="transparent")
            quadro.pack(fill="x", pady=1)
            ctk.CTkButton(
                quadro, text="✕", width=28, fg_color="transparent",
                text_color=("black", "white"), hover_color=("#e06666", "#a33"),
                command=lambda i=item: self.remover(i)).pack(side="right")
            item["botao"] = ctk.CTkButton(
                quadro, text=Path(caminho).name[:24], width=160, anchor="w",
                fg_color="transparent", text_color=("black", "white"),
                command=lambda i=item: self.selecionar(self.itens.index(i)))
            item["botao"].pack(side="left", fill="x", expand=True)
            self._aceitar_arrastados(quadro)
            self.itens.append(item)
        if caminhos:
            self.selecionar(len(self.itens) - len(caminhos))
        if ignorados:
            messagebox.showinfo(
                "Arquivos ignorados",
                f"{ignorados} item(ns) não eram fotos ({', '.join(EXTENSOES)}).")

    def remover(self, item):
        """Tira só esta foto da lista. O arquivo no computador não é apagado."""
        self._aplicar_pendente()
        posicao = self.itens.index(item)
        item["quadro"].destroy()
        del self.itens[posicao]
        if not self.itens:
            self.limpar()
            return
        atual = self.atual
        if atual > posicao or atual == len(self.itens):
            atual -= 1
        self.atual = None
        self.selecionar(atual)

    def limpar(self):
        if self._espera:
            self.after_cancel(self._espera[0])
            self._espera = None
        for item in self.itens:
            item["quadro"].destroy()
        self.itens, self.atual, self._previa = [], None, None
        self.caixa_titulo.delete("1.0", "end")
        self.caixa_lista.delete("1.0", "end")
        self.caixa_linhas.delete("1.0", "end")
        self.aviso.configure(text="")
        self._sem_previa("Lista vazia. Arraste as fotos para cá.")
        self._atualizar_alerta()

    def selecionar(self, posicao):
        self._aplicar_pendente()
        self.atual = posicao
        for i, item in enumerate(self.itens):
            item["botao"].configure(
                fg_color=("gray75", "gray30") if i == posicao else "transparent")
        item = self.itens[posicao]
        self._preencher(self.caixa_titulo, item["titulo"])
        self._preencher(self.caixa_lista, item["lista"])
        self._preencher(self.caixa_linhas, "\n".join(item["linhas"]))
        self._mostrar()

    def colar_titulos(self):
        if not self.itens:
            messagebox.showinfo("Títulos", "Adicione as fotos primeiro.")
            return
        janela = ctk.CTkToplevel(self)
        janela.title("Colar vários títulos")
        janela.geometry("620x420")
        janela.after(100, janela.grab_set)
        ctk.CTkLabel(janela, text="Um título por linha, na mesma ordem das fotos da lista."
                     ).pack(padx=10, pady=10)
        caixa = ctk.CTkTextbox(janela, wrap="none")
        caixa.pack(fill="both", expand=True, padx=10)

        def aplicar():
            titulos = [t.strip() for t in caixa.get("1.0", "end").splitlines() if t.strip()]
            if len(titulos) != len(self.itens):
                messagebox.showwarning(
                    "Quantidade diferente",
                    f"São {len(self.itens)} fotos e {len(titulos)} títulos.", parent=janela)
                return
            for item, texto in zip(self.itens, titulos):
                item["titulo"], item["linhas"] = texto, titulo.extrair(texto)
                item["lista"], item["ignoradas"] = "", []
            janela.destroy()
            self.atual = None
            self.selecionar(0)

        ctk.CTkButton(janela, text="Aplicar", command=aplicar).pack(pady=10)

    # ---------- edição ----------
    def _preencher(self, caixa, texto):
        caixa.delete("1.0", "end")
        caixa.insert("1.0", texto)

    def _agendar(self, funcao):
        # Espera você parar de digitar antes de redesenhar.
        if self._espera:
            self.after_cancel(self._espera[0])
        self._espera = (self.after(350, self._aplicar_pendente), funcao)

    def _aplicar_pendente(self):
        if self._espera:
            identificador, funcao = self._espera
            self._espera = None
            self.after_cancel(identificador)
            funcao()

    def _leu_titulo(self):
        if self.atual is None:
            return
        item = self.itens[self.atual]
        texto = " ".join(self.caixa_titulo.get("1.0", "end").split())
        if texto == item["titulo"]:
            return
        item["titulo"] = texto
        if item["lista"]:  # a lista completa colada vale mais que o título
            self._atualizar_alerta()
            return
        item["linhas"] = titulo.extrair(texto)
        self._preencher(self.caixa_linhas, "\n".join(item["linhas"]))
        self._mostrar()

    def _leu_lista(self):
        if self.atual is None:
            return
        item = self.itens[self.atual]
        texto = self.caixa_lista.get("1.0", "end").strip()
        if texto == item["lista"]:
            return
        item["lista"] = texto
        self._resumir(item)

    def _resumir(self, item):
        if item["lista"]:
            item["linhas"], item["ignoradas"] = lista.resumir(
                item["lista"], self.mostrar_motor.get())
        else:
            item["linhas"], item["ignoradas"] = titulo.extrair(item["titulo"]), []
        self._preencher(self.caixa_linhas, "\n".join(item["linhas"]))
        self._mostrar()

    def _trocar_motor(self):
        self._aplicar_pendente()
        for item in self.itens:
            if item["lista"] and item is not self.itens[self.atual]:
                item["linhas"], item["ignoradas"] = lista.resumir(
                    item["lista"], self.mostrar_motor.get())
        if self.atual is not None and self.itens[self.atual]["lista"]:
            self._resumir(self.itens[self.atual])

    def _editou_linhas(self):
        if self.atual is None:
            return
        texto = self.caixa_linhas.get("1.0", "end")
        self.itens[self.atual]["linhas"] = [
            linha.strip() for linha in texto.splitlines() if linha.strip()]
        self._mostrar()

    def _montar(self, item):
        caminho = item["caminho"]
        if self.tirar_fundo.get():
            foto = self._peca(item)
        else:
            foto = imagem.abrir_foto(caminho)
        return imagem.montar(foto, item["linhas"], self.fundos.get(self.fundo.get()))

    def _peca(self, item):
        """Recorte já sem as sobras (guardado para não refazer a cada tecla)."""
        chave = (self.limpar_sobras.get(), tuple(item["cliques"]))
        if item["cache"][0] != chave:
            peca = sobras.limpar(recorte.recortar(item["caminho"]), *chave)
            item["cache"] = (chave, peca)
        return item["cache"][1]

    # ---------- apagar sobras ----------
    def _clicou_previa(self, evento):
        if self.atual is None or self._previa is None or not self.tirar_fundo.get():
            return
        item, quadro = self.itens[self.atual], self.rotulo_previa
        if recorte.pronta(item["caminho"]) is None:
            return
        lado = quadro._apply_widget_scaling(TAMANHO_PREVIA)
        x = (evento.x_root - quadro.winfo_rootx() - (quadro.winfo_width() - lado) / 2)
        y = (evento.y_root - quadro.winfo_rooty() - (quadro.winfo_height() - lado) / 2)
        peca = self._peca(item)
        ponto = imagem.ponto_na_foto(peca, self.fundos.get(self.fundo.get()),
                                     x * imagem.TAMANHO / lado, y * imagem.TAMANHO / lado,
                                     item["linhas"])
        if ponto is None:
            return
        if sobras.apagar_pedaco(peca, *ponto) is None:
            self.aviso.configure(
                text="Ali não há pedaço solto. O que encosta na peça não dá para apagar.")
            return
        item["cliques"].append(ponto)
        self._mostrar()

    def desfazer(self):
        if self.atual is None or not self.itens[self.atual]["cliques"]:
            self.aviso.configure(text="Não há clique para desfazer nesta foto.")
            return
        self.itens[self.atual]["cliques"].pop()
        self._mostrar()

    def _recortar_em_segundo_plano(self, caminho):
        # O recorte demora alguns segundos: roda à parte para a janela não travar.
        if caminho not in self._recortando:
            self._recortando.add(caminho)

            def trabalho():
                try:
                    recorte.recortar(caminho)
                except Exception as erro:  # qualquer falha vira aviso na tela
                    self._erros[caminho] = str(erro)

            tarefa = threading.Thread(target=trabalho, daemon=True)
            tarefa.start()
            self._esperar_recorte(tarefa, caminho)

    def _esperar_recorte(self, tarefa, caminho):
        if tarefa.is_alive():
            self.after(200, self._esperar_recorte, tarefa, caminho)
            return
        self._recortando.discard(caminho)
        if self.atual is not None and self.itens[self.atual]["caminho"] == caminho:
            self._mostrar()

    def _mostrar(self):
        item = self.itens[self.atual]
        caminho = item["caminho"]
        self._atualizar_alerta()
        if self.tirar_fundo.get() and recorte.pronta(caminho) is None:
            if caminho in self._erros:
                self.aviso.configure(
                    text=f"Não consegui tirar o fundo: {self._erros[caminho]}")
            else:
                self._sem_previa("Tirando o fundo...")
                self.aviso.configure(text="Aguarde alguns segundos.")
                self._recortar_em_segundo_plano(caminho)
            return
        try:
            pronta = self._montar(item)
        except (OSError, ValueError) as erro:
            self.aviso.configure(text=f"Não consegui montar: {erro}")
            return
        self._previa = ctk.CTkImage(pronta, size=(TAMANHO_PREVIA, TAMANHO_PREVIA))
        self.rotulo_previa.configure(image=self._previa, text="")
        if item["ignoradas"]:
            aviso = ("Atenção, ficou de fora (veículo desconhecido):\n"
                     + "\n".join(l[:45] for l in item["ignoradas"][:3]))
        elif not item["titulo"] and not item["linhas"]:
            aviso = "Digite ou cole o título do anúncio."
        elif not item["linhas"]:
            aviso = ("Não reconheci nenhum veículo. Escreva as linhas à mão ou "
                     "Ao salvar, o carro entra no banco sozinho.")
        elif any(not any(c.isdigit() for c in linha[-4:]) and "diante" not in linha
                 for linha in item["linhas"] if " - " in linha):
            aviso = "Atenção: há veículo sem ano. Confira."
        else:
            aviso = "Confira a lista antes de salvar."
        self.aviso.configure(text=aviso)

    # ---------- banco de carros ----------
    def abrir_banco(self):
        janela = ctk.CTkToplevel(self)
        janela.title("Banco de carros")
        janela.geometry("760x560")
        janela.after(100, janela.grab_set)
        ctk.CTkLabel(janela, text="marca;modelo;como aparece no título\n"
                     "Edite aqui, ou copie para uma IA e cole a resposta no lugar de tudo."
                     ).pack(padx=10, pady=10)
        botoes = ctk.CTkFrame(janela, fg_color="transparent")
        botoes.pack(side="bottom", fill="x", padx=10, pady=10)
        caixa = ctk.CTkTextbox(janela, wrap="none", undo=True)
        caixa.pack(fill="both", expand=True, padx=10)
        self._preencher(caixa, titulo.ARQUIVO_VEICULOS.read_text(encoding="utf-8-sig"))

        def copiar():
            self.clipboard_clear()
            self.clipboard_append(banco.pedido_para_ia(caixa.get("1.0", "end")))
            messagebox.showinfo(
                "Copiado", "Agora cole na IA (Ctrl+V). Depois copie a resposta, "
                "selecione tudo aqui (Ctrl+A), cole e clique em Salvar.", parent=janela)

        def salvar():
            texto, erros = banco.conferir(caixa.get("1.0", "end"))
            if erros:
                messagebox.showerror(
                    "Não salvei", "Estas linhas não estão no formato "
                    "marca;modelo;apelidos:\n\n" + "\n".join(erros[:8]), parent=janela)
                return
            antes = len(titulo.ARQUIVO_VEICULOS.read_text(encoding="utf-8-sig").splitlines())
            depois = len(texto.splitlines())
            if depois < antes * 0.8 and not messagebox.askyesno(
                    "Lista bem menor", f"A lista vai de {antes - 1} para {depois - 1} "
                    "linhas. Salvar mesmo assim?", parent=janela):
                return
            banco.salvar(texto)
            janela.destroy()

        ctk.CTkButton(botoes, text="Salvar", command=salvar).pack(side="right", padx=5)
        ctk.CTkButton(botoes, text="Copiar para a IA", command=copiar).pack(
            side="left", padx=5)
        ctk.CTkButton(botoes, text="Mostrar o arquivo na pasta", fg_color="gray40",
                      command=lambda: subprocess.Popen(
                          ["explorer", "/select,", str(titulo.ARQUIVO_VEICULOS)])
                      ).pack(side="left", padx=5)

    # ---------- salvar ----------
    def _salvar(self, item):
        destino = imagem.salvar(self._montar(item), item["caminho"])
        self._ultima_pasta = destino.parent
        # Carro que ainda não estava no banco passa a ser reconhecido no título.
        banco.anotar_nao_reconhecido(item.get("titulo", ""))
        self._aprendidos += banco.aprender(item["linhas"])
        return destino

    def salvar_atual(self):
        self._aplicar_pendente()
        if self.atual is None:
            return
        item = self.itens[self.atual]
        if not item["linhas"]:
            messagebox.showwarning("Falta a lista", "Não há compatibilidades nesta foto.")
            return
        if self._pendencias(item) and not messagebox.askyesno(
                "Há avisos nesta foto",
                "Há avisos sobre esta lista (veja embaixo da imagem).\n"
                "Salvar mesmo assim?"):
            return
        self._aprendidos = []
        try:
            destino = self._salvar(item)
        except Exception as erro:
            messagebox.showerror("Erro ao salvar", str(erro))
            return
        texto = f"Salva: {destino.name}"
        if self._aprendidos:
            texto += "\nNovo no banco de carros: " + ", ".join(self._aprendidos)
        self.aviso.configure(text=texto)

    def salvar_todas(self):
        self._aplicar_pendente()
        salvas, falhas = 0, []
        self._aprendidos = []
        for numero, item in enumerate(self.itens, 1):
            self.aviso.configure(text=f"Salvando {numero} de {len(self.itens)}...")
            self.update_idletasks()
            nome = Path(item["caminho"]).name
            if not item["linhas"]:
                falhas.append(f"{nome}: sem compatibilidades")
                continue
            if self._pendencias(item):
                falhas.append(f"{nome}: há aviso (Corrigir ou Ignorar)")
                continue
            try:
                self._salvar(item)
                salvas += 1
            except Exception as erro:
                falhas.append(f"{nome}: {erro}")
        texto = f"{salvas} foto(s) salva(s)."
        if self._aprendidos:
            texto += "\n\nNovo no banco de carros: " + ", ".join(self._aprendidos)
        if falhas:
            texto += "\n\nNão salvas:\n" + "\n".join(falhas[:15])
        messagebox.showinfo("Pronto", texto)

    def abrir_pasta(self):
        if self._ultima_pasta:
            os.startfile(self._ultima_pasta)
        else:
            messagebox.showinfo("Pasta", "Salve uma foto primeiro.")


if __name__ == "__main__":
    App().mainloop()
