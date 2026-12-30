"""Prova que o Whisper funciona neste computador. Roda com o Python da .venv."""

import sys
import tempfile
import time
import wave
from pathlib import Path

PROJETO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJETO / "back"))

import bloqueio  # noqa: E402

ERRO_BIBLIOTECA = 3
ERRO_DOWNLOAD = 4
ERRO_WHISPER = 5
ERRO_BLOQUEIO = 6


def informar(erro, codigo):
    """Mostra o erro. Se foi a proteção do Windows, explica e troca o código."""
    print(f"      Detalhe técnico: {type(erro).__name__}: {erro}")
    arquivo = bloqueio.arquivo_bloqueado(erro)
    if arquivo:
        print("\n" + bloqueio.explicar(arquivo), flush=True)
        return ERRO_BLOQUEIO
    return codigo


def mostrar_download(baixado, total):
    print(f"\r      {100 * baixado // total}%", end="\n" if baixado == total else "", flush=True)


def main():
    try:
        import ctranslate2, faster_whisper, flask, numpy, onnxruntime, waitress  # noqa: E401,F401
    except (ImportError, OSError) as erro:
        return informar(erro, ERRO_BIBLIOTECA)

    import transcricao

    modelo_rapido = transcricao.QUALIDADES["rapida"]
    if not transcricao.modelo_ja_baixado(modelo_rapido):
        megas = transcricao.tamanho_do_modelo(modelo_rapido) // 1024**2
        print(f"      Baixando o modelo da qualidade Rápida ({megas} MB, só na primeira vez)...", flush=True)
    try:
        transcricao.baixar_modelo(modelo_rapido, mostrar_download)
    except Exception as erro:
        return informar(erro, ERRO_DOWNLOAD)

    try:
        inicio = time.perf_counter()
        modelo = transcricao.carregar_modelo(modelo_rapido)
        carregou = time.perf_counter() - inicio

        # Cria um áudio de teste com chiado baixo e nome com espaço e acento.
        # Assim testamos também a abertura de arquivos, e não só o Whisper.
        chiado = numpy.random.default_rng(1).integers(-300, 300, 16000 * 2, dtype=numpy.int16)
        with tempfile.TemporaryDirectory(dir=PROJETO, prefix=".teste-") as pasta:
            arquivo = Path(pasta) / "áudio de verificação.wav"
            with wave.open(str(arquivo), "wb") as som:
                som.setnchannels(1)
                som.setsampwidth(2)
                som.setframerate(16000)
                som.writeframes(chiado.tobytes())
            list(modelo.transcribe(str(arquivo), language="pt", vad_filter=True)[0])
            list(modelo.transcribe(str(arquivo), language="pt", word_timestamps=True)[0])
    except Exception as erro:
        return informar(erro, ERRO_WHISPER)

    motor = modelo.model
    print(f"      Whisper aberto em {carregou:.1f} s, usando: {motor.device} ({motor.compute_type}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
