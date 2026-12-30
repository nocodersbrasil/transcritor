"""Peça: BACK. Liga o app neste computador e responde aos pedidos da tela."""

import io
import json
import shutil
import socket
import sqlite3
import sys
import threading
import urllib.request
import uuid
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ferramentas"))

import bloqueio  # noqa: E402

try:
    from flask import Flask, jsonify, request, send_file, send_from_directory
    from waitress import create_server
except (ImportError, OSError) as erro:
    arquivo = bloqueio.arquivo_bloqueado(erro)
    print("\n" + (bloqueio.explicar(arquivo) if arquivo else
                  "O Transcritor não ligou porque falta uma parte da instalação.\n"
                  "Abra o instalar.bat. Quando terminar, volte ao abrir.bat.\n\n"
                  f"Detalhe técnico: {erro}"))
    sys.exit(1)

import audio  # noqa: E402
import legendas  # noqa: E402
import mensagens  # noqa: E402
import tarefas  # noqa: E402
import transcricao  # noqa: E402
from tarefas import banco  # noqa: E402

FRONT = tarefas.PROJETO / "front"
PORTAS = range(5151, 5161)
LIMITE = 4 * 1024**3

app = Flask(__name__, static_folder=None)
controle = tarefas.Tarefas()


def recusar(mensagem, codigo):
    return jsonify(mensagem=mensagem), codigo


@app.before_request
def so_este_computador():
    """Impede que outros sites abertos no navegador conversem com o app."""
    if request.host.split(":")[0] not in ("127.0.0.1", "localhost"):
        return recusar("Endereço não permitido. Abra o Transcritor pelo abrir.bat.", 403)
    if request.method != "GET" and request.headers.get("X-Transcritor") != "1":
        return recusar("Pedido não permitido. Abra o Transcritor pelo abrir.bat.", 403)
    return None


@app.after_request
def cabecalhos(resposta):
    resposta.headers["Cache-Control"] = "no-store"
    resposta.headers["Content-Security-Policy"] = "default-src 'self'"
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    return resposta


@app.get("/")
def tela():
    return send_from_directory(FRONT, "index.html")


@app.get("/<path:nome>")
def arquivos_da_tela(nome):
    return send_from_directory(FRONT, nome)


@app.get("/api/estado")
def estado():
    falta_baixar = {qualidade: transcricao.tamanho_do_modelo(modelo)
                    for qualidade, modelo in transcricao.QUALIDADES.items()
                    if not transcricao.modelo_ja_baixado(modelo)}
    return jsonify(
        app="transcritor",
        pasta=str(tarefas.PROJETO),
        pasta_historico=str(banco.PASTA),
        ffmpeg=audio.ffmpeg_instalado(),
        falta_baixar=falta_baixar,
        tarefa=controle.estado(),
    )


@app.get("/api/transcricoes")
def historico():
    pular = max(0, request.args.get("pular", 0, type=int))
    return jsonify(banco.listar(request.args.get("busca", "")[:200], pular))


@app.get("/api/transcricoes/<int:codigo>")
def abrir_transcricao(codigo):
    item = banco.abrir(codigo)
    if not item or item["status"] != "pronto":
        return recusar(mensagens.FORA_DO_HISTORICO, 404)
    return jsonify(id=codigo, nome=item["nome_arquivo"], criado_em=item["criado_em"],
                   duracao_seg=item["duracao_seg"], qualidade=item["qualidade"],
                   paragrafos=item["texto"].split("\n"))


@app.get("/api/transcricoes/<int:codigo>/<formato>")
def baixar(codigo, formato):
    item = banco.abrir(codigo)
    if not item or item["status"] != "pronto" or formato not in ("txt", "srt"):
        return recusar(mensagens.FORA_DO_HISTORICO, 404)
    if formato == "txt":
        conteudo = legendas.txt(item["trechos"]).encode("utf-8-sig")
    else:
        conteudo = legendas.srt(item["trechos"]).encode("utf-8")
    return send_file(io.BytesIO(conteudo), mimetype="application/octet-stream", as_attachment=True,
                     download_name=f"{Path(item['nome_arquivo']).stem}.{formato}")


@app.delete("/api/transcricoes/<int:codigo>")
def excluir(codigo):
    if not banco.excluir(codigo):
        return recusar("Não dá para excluir agora. Se a transcrição ainda está em andamento, "
                       "espere terminar ou cancele. Se já foi excluída, abra o Histórico de novo.", 409)
    controle.esquecer(codigo)
    return jsonify(ok=True)


@app.errorhandler(sqlite3.Error)
def problema_no_banco(erro):
    print(f"  Detalhe técnico: {type(erro).__name__}: {erro}", flush=True)
    return recusar(mensagens.BANCO_COM_PROBLEMA, 500)


@app.post("/api/transcricoes")
def enviar():
    nome = Path(request.args.get("nome", "").replace("\\", "/")).name
    qualidade = request.args.get("qualidade")
    if qualidade not in transcricao.QUALIDADES:
        return recusar("Escolha a qualidade: Rápida ou Melhor.", 400)
    aviso = mensagens.conferir_nome(nome)
    if aviso:
        return recusar(aviso, 415)
    if mensagens.eh_video(nome) and not audio.ffmpeg_instalado():
        return recusar(mensagens.SEM_FFMPEG, 424)
    tamanho = request.content_length or 0
    if not tamanho:
        return recusar(mensagens.ARQUIVO_VAZIO, 400)
    if tamanho > LIMITE:
        return recusar(mensagens.ARQUIVO_GRANDE, 413)
    if shutil.disk_usage(tarefas.PROJETO).free < tamanho + 500 * 1024**2:
        return recusar(mensagens.SEM_ESPACO.format(gb=tamanho // 1024**3 + 1), 507)
    try:
        codigo = controle.reservar(nome, qualidade)
    except tarefas.Ocupado:
        return recusar(mensagens.OCUPADO, 409)

    copia = tarefas.TEMPORARIOS / f"{uuid.uuid4().hex}{Path(nome).suffix.lower()}"
    try:
        with open(copia, "wb") as saida:
            while pedaco := request.stream.read(1024 * 1024):
                if not controle.continua(codigo):
                    break
                saida.write(pedaco)
        controle.comecar(codigo, copia)
    except OSError:
        tarefas.apagar(copia)
        controle.falhar(codigo, mensagens.PAROU)
    return jsonify(id=codigo)


@app.post("/api/cancelar")
def cancelar():
    return jsonify(cancelou=controle.cancelar())


@app.post("/api/limpar")
def limpar():
    try:
        controle.limpar()
    except tarefas.Ocupado:
        return recusar(mensagens.OCUPADO, 409)
    return jsonify(ok=True)


def quem_usa(porta):
    """Diz qual pasta do Transcritor já está aberta nesta porta, se houver."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/estado", timeout=3) as resposta:
            dados = json.load(resposta)
        return dados.get("pasta") if dados.get("app") == "transcritor" else None
    except (OSError, ValueError, AttributeError):
        return None


def abrir_porta():
    """Reserva uma porta só para este app. Devolve (conexão, porta) ou (None, porta) se já aberto."""
    for porta in PORTAS:
        conexao = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        conexao.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            conexao.bind(("127.0.0.1", porta))
            return conexao, porta
        except OSError:
            conexao.close()
            if quem_usa(porta) == str(tarefas.PROJETO):
                return None, porta
    return None, None


def main():
    conexao, porta = abrir_porta()
    if porta is None:
        print("Não consegui ligar o Transcritor: outros programas estão ocupando as portas que ele usa.\n"
              "Reinicie o computador e abra o abrir.bat de novo.")
        return 1
    endereco = f"http://127.0.0.1:{porta}"
    abrir_navegador = "--sem-navegador" not in sys.argv
    if conexao is None:
        print("O Transcritor já estava aberto. Mostrando a tela no navegador.")
        if abrir_navegador:
            webbrowser.open(endereco)
        return 0

    try:
        banco.preparar()
    except sqlite3.Error as erro:
        print(f"\n{mensagens.BANCO_COM_PROBLEMA}\n\nDetalhe técnico: {erro}")
        return 1
    tarefas.limpar_temporarios()
    servidor = create_server(app, sockets=[conexao], threads=8, max_request_body_size=LIMITE + 1024)
    linha = "=" * 64
    print(f"\n{linha}\n  O TRANSCRITOR ESTÁ LIGADO\n{linha}\n")
    print(f"  A tela abre no navegador. Se não abrir, digite lá:\n  {endereco}\n")
    print("  DEIXE ESTA JANELA ABERTA enquanto usa o Transcritor.")
    print("  Pode minimizar.\n")
    print("  PARA FECHAR O TRANSCRITOR: feche esta janela no X.")
    print("  Fechar só o navegador não desliga o app.\n")
    print("  Os textos ficam salvos no histórico, neste computador, no arquivo:")
    print(f"  {banco.ARQUIVO}")
    print(linha, flush=True)
    if abrir_navegador:
        threading.Timer(0.5, webbrowser.open, [endereco]).start()
    servidor.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
