"""Peça: BACK. Cuida do Whisper, o programa que transforma fala em texto."""

import hashlib
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from modelos import MODELOS, QUALIDADES  # noqa: F401

PASTA_MODELOS = Path(__file__).resolve().parent.parent / "modelos"
PEDACO = 1024 * 1024
TENTATIVAS = 4


class DownloadIncompleto(Exception):
    """O modelo não chegou inteiro. O que já veio fica guardado para a próxima vez."""


def modelo_ja_baixado(nome):
    return (PASTA_MODELOS / nome / "download-completo.txt").is_file()


def tamanho_do_modelo(nome):
    return sum(tamanho for tamanho, _ in MODELOS[nome]["arquivos"].values())


def _impressao_digital(caminho):
    with open(caminho, "rb") as arquivo:
        return hashlib.file_digest(arquivo, "sha256").hexdigest()


def _baixar_arquivo(url, destino, tamanho, digital, avisar):
    """Baixa um arquivo continuando de onde parou, e confere se chegou perfeito."""
    if destino.is_file() and destino.stat().st_size == tamanho:
        avisar(tamanho)
        return
    parcial = destino.with_name(destino.name + ".parcial")
    ultimo_erro = None
    for tentativa in range(TENTATIVAS):
        if tentativa:
            time.sleep(2 * tentativa)
        ja_tem = parcial.stat().st_size if parcial.exists() else 0
        if ja_tem > tamanho:
            parcial.unlink()
            ja_tem = 0
        try:
            if ja_tem < tamanho:
                avisar(ja_tem)
                pedido = urllib.request.Request(url, headers={"User-Agent": "transcritor"})
                if ja_tem:
                    pedido.add_header("Range", f"bytes={ja_tem}-")
                with urllib.request.urlopen(pedido, timeout=30) as resposta:
                    if resposta.status != 206:  # o site mandou o arquivo desde o começo
                        ja_tem = 0
                    with open(parcial, "ab" if ja_tem else "wb") as saida:
                        while pedaco := resposta.read(PEDACO):
                            saida.write(pedaco)
                            ja_tem += len(pedaco)
                            avisar(ja_tem)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as erro:
            ultimo_erro = erro
            continue
        if ja_tem < tamanho:
            continue
        if _impressao_digital(parcial) == digital:
            parcial.replace(destino)
            avisar(tamanho)
            return
        parcial.unlink()  # chegou estragado: recomeça este arquivo
    raise DownloadIncompleto(f"{destino.name}: {ultimo_erro or 'arquivo incompleto'}")


def baixar_modelo(nome, ao_baixar=None):
    """Baixa o modelo uma única vez. 'ao_baixar' recebe quantos bytes já chegaram e o total."""
    pasta = PASTA_MODELOS / nome
    if modelo_ja_baixado(nome):
        return pasta
    pasta.mkdir(parents=True, exist_ok=True)
    modelo = MODELOS[nome]
    total = tamanho_do_modelo(nome)
    prontos = 0
    for arquivo, (tamanho, digital) in modelo["arquivos"].items():
        url = f"https://huggingface.co/{modelo['endereco']}/resolve/{modelo['versao']}/{arquivo}"

        def avisar(bytes_do_arquivo, antes=prontos):
            if ao_baixar:
                ao_baixar(antes + bytes_do_arquivo, total)

        _baixar_arquivo(url, pasta / arquivo, tamanho, digital, avisar)
        prontos += tamanho
    (pasta / "download-completo.txt").write_text(modelo["versao"], encoding="utf-8")
    return pasta


def carregar_modelo(nome):
    """Abre o modelo sempre no processador (CPU), mesmo que exista placa de vídeo."""
    from faster_whisper import WhisperModel

    pasta = baixar_modelo(nome)
    processadores = os.cpu_count() or 4
    # O Windows costuma contar cada núcleo como dois; usar metade deixa o PC respirar.
    nucleos = min(processadores, max(4, processadores // 2))
    return WhisperModel(str(pasta), device="cpu", compute_type="int8", cpu_threads=nucleos)


def transcrever(modelo, arquivo, ao_avancar=None, ao_comecar=None):
    """Transforma a fala do arquivo em trechos com o tempo de cada palavra.

    'ao_comecar' recebe a duração quando o áudio está preparado e a transcrição vai iniciar.
    'ao_avancar' recebe a porcentagem e o trecho que acabou de ficar pronto.
    """
    trechos_do_whisper, dados = modelo.transcribe(
        str(arquivo),
        language="pt",
        word_timestamps=True,
        vad_filter=True,  # pula os silêncios
        # Sem isto, o Whisper às vezes entra em repetição e inventa frases.
        condition_on_previous_text=False,
    )
    duracao = dados.duration
    if ao_comecar:
        ao_comecar(round(duracao, 3))

    def tempo(segundos):
        return round(min(float(segundos), duracao), 3)

    trechos = []
    for item in trechos_do_whisper:
        trecho = {
            "inicio": tempo(item.start),
            "fim": tempo(item.end),
            "texto": item.text.strip(),
            "palavras": [
                {
                    "inicio": tempo(palavra.start),
                    "fim": tempo(palavra.end),
                    "palavra": palavra.word.strip(),
                    "confianca": round(float(palavra.probability), 3),
                }
                for palavra in item.words or []
            ],
        }
        trechos.append(trecho)
        if ao_avancar:
            ao_avancar(min(99, int(100 * trecho["fim"] / duracao)), trecho)
    return {"duracao": round(duracao, 3), "trechos": trechos}
