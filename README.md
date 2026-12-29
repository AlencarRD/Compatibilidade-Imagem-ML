# Compatibilidade nas fotos (Mercado Livre)

Lê o título do anúncio e escreve as compatibilidades na foto da peça.

## Como usar

1. Dê dois cliques em `abrir.bat`.
2. Arraste uma ou várias fotos (ou uma pasta) para a janela, ou clique em **Adicionar fotos**.
   O **✕** ao lado do nome tira só aquela foto da lista (o arquivo não é apagado).
3. Cole o título. A lista e a imagem aparecem na hora.
4. Corrija a lista se precisar e clique em **Salvar esta foto** ou **Salvar todas**.

As imagens prontas vão para a pasta `prontas`, ao lado da foto original.
A original não é alterada.

**Várias de uma vez:** se o nome do arquivo já for o título (use `17-21` no lugar
de `17/21`, porque o Windows não aceita barra), a lista sai sozinha. Ou use
**Colar vários títulos**.

Use a imagem pronta como segunda foto do anúncio, deixando a capa limpa.

## Lista completa (catálogo ou outro anúncio)

Na aba **Lista completa**, cole a lista de compatibilidades. O programa junta os
anos de cada veículo para caber na imagem. Aceita blocos `Montadora/Modelo/Ano/Motor`
e linhas como `Jeep Compass 2.0 Trailhawk 2017/2024`. **Mostrar motor e versão**
liga ou desliga o detalhe. Enquanto houver lista colada, ela vale no lugar do título.
Sempre confira o resumo: se algo ficar de fora, o programa avisa.

## Fundos

Escolha o fundo no alto da coluna da direita. Para acrescentar outro, coloque uma
imagem quadrada na pasta `fundos` e abra o programa de novo. Se ela tiver logo no
topo, escreva "com logo" no nome do arquivo.

## Tirar o fundo da peça

A opção **Tirar o fundo da foto** já vem marcada. O recorte é feito no seu
computador (rembg), sem enviar as fotos para a internet. A primeira foto demora
mais. Use a foto original da peça, sem a moldura da loja, e confira o resultado.

Na primeira vez em um computador, o `abrir.bat` instala o necessário (cerca de
350 MB, precisa de internet e de Python instalado).

**Sobras no recorte:** a opção **Apagar sobras soltas na borda** já vem marcada.
Se ainda sobrar algo, clique em cima dele na imagem. **Desfazer o último apagar**
volta atrás. Só dá para apagar o que está separado da peça. Em kit com peça
pequena encostada na borda da foto, desmarque a opção.

## Banco de carros

Se o programa não reconhecer um carro, escreva a linha na caixa de
compatibilidades no formato `Marca - Modelo 2020 a 2024` e salve a imagem: ele
entra no banco sozinho e passa a ser reconhecido nos próximos títulos.

O botão **Banco de carros** permite editar a lista, ou **Copiar para a IA**, colar
a resposta de volta e salvar. A versão anterior fica em `veiculos_anterior.csv`.

## Conferir com a FIPE

Embaixo da imagem o programa avisa quando o carro não existiu daquele jeito:
ano, motor, combustível, tração, câmbio, válvulas, turbo e versão. Ele olha as
linhas da imagem, o título e a lista colada. **Corrigir** ajusta as linhas da
imagem (o título você corrige à mão); **Ignorar** mantém como está. Ele não sabe
se a peça serve no carro.

`definir_chave.bat` guarda a chave gratuita do serviço (1.000 consultas por dia
em vez de 500). Com a página ligada, o download continua sozinho (tenta a cada 2 horas até
completar). A ordem das marcas está na lista `FILA` de `baixar_fipe.py`. Ele baixa os carros (limite diário do serviço: rode de novo no dia
seguinte para continuar). Só as marcas em `carros_fipe_completas.txt` são
conferidas.

## Página para outros computadores (mesma rede)

1. `definir_senha.bat`: escolha a senha.
2. `abrir_pagina.bat`: liga (ou reinicia) e mostra o endereço. Se o Windows
   perguntar, permita o acesso em redes privadas.
3. `iniciar_com_windows.bat`: liga sozinha ao entrar no Windows.

Sem `senha.txt`, a página só abre neste computador. As imagens prontas ficam em
`web_prontas` por 1 dia útil.

## O que cada arquivo faz

| Arquivo | Função |
|---|---|
| `app.py` | a janela do programa |
| `titulo.py` | lê o título |
| `imagem.py` | desenha a imagem (cores, faixas e letra) |
| `recorte.py` | tira o fundo da peça |
| `banco.py` | aprende carros novos e confere o banco |
| `lista.py` | resume a lista completa colada |\n| `sobras.py` | apaga o que sobrou do recorte |
| `veiculos.csv` | lista de veículos |
| `test_titulo.py` | testes da leitura de títulos |
