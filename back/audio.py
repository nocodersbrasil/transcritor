"""Peça: BACK. Usa o FFmpeg para tirar o áudio dos vídeos e o ffprobe para ler a duração."""

import json
import os
import shutil
import subprocess
from pathlib import Path


em_uso = None  # o FFmpeg ou ffprobe que está rodando agora


class SemFFmpeg(Exception):
    """O FFmpeg não está instalado neste computador."""


class SemAudio(Exception):
    """O vídeo existe, mas não tem som."""


class ArquivoIlegivel(Exception):
    """O FFmpeg não conseguiu ler o arquivo."""


def encontrar_programa(nome):
    """Devolve o caminho de 'ffmpeg' ou 'ffprobe', ou None se não existir.

    Logo depois de instalado, o FFmpeg pode ainda não estar no PATH (a lista de
    pastas onde o Windows procura programas). Por isso olhamos também na pasta
    em que o winget instala.
    """
    no_path = shutil.which(nome)
    if no_path:
        return no_path

    pacotes = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    achados = sorted(pacotes.glob(f"Gyan.FFmpeg_*/*/bin/{nome}.exe"))
    return str(achados[-1]) if achados else None


def ffmpeg_instalado():
    return bool(encontrar_programa("ffmpeg") and encontrar_programa("ffprobe"))


def _abrir(nome, *opcoes):
    global em_uso
    programa = encontrar_programa(nome)
    if not programa:
        raise SemFFmpeg(nome)
    try:
        em_uso = subprocess.Popen(
            [programa, "-v", "error", *opcoes], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace")
        return em_uso
    except OSError as erro:
        erro.filename = programa  # se o Windows bloquear, a mensagem diz qual arquivo foi
        raise


def ler_dados(video):
    """Devolve a duração em segundos (ou None). Reclama se não houver som."""
    # "protocol_whitelist file": o arquivo não pode mandar o FFmpeg buscar nada na internet.
    processo = _abrir("ffprobe", "-protocol_whitelist", "file", "-of", "json",
                      "-show_entries", "format=duration:stream=codec_type", str(video))
    saida = processo.communicate()[0]
    try:
        dados = json.loads(saida)
    except ValueError:
        dados = {}
    tipos = [faixa.get("codec_type") for faixa in dados.get("streams", [])]
    if processo.returncode != 0 or not tipos:
        raise ArquivoIlegivel(str(video))
    if "audio" not in tipos:
        raise SemAudio(str(video))
    try:
        return float(dados["format"]["duration"]) or None
    except (KeyError, ValueError):
        return None


def extrair_audio(video, destino, duracao=None, ao_avancar=None):
    """Grava só o som do vídeo, no formato que o Whisper usa (16 mil amostras, um canal)."""
    processo = _abrir(
        "ffmpeg", "-nostdin", "-y", "-protocol_whitelist", "file", "-i", str(video),
        "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
        # Se o som começa depois da imagem, completa com silêncio: a legenda fica no tempo certo.
        "-af", "aresample=async=1:first_pts=0",
        "-c:a", "pcm_s16le", "-progress", "pipe:1", str(destino))
    for linha in processo.stdout:
        nome, _, valor = linha.strip().partition("=")
        if nome == "out_time_us" and valor.isdigit() and duracao and ao_avancar:
            ao_avancar(min(99, int(int(valor) / 10_000 / duracao)))
    if processo.wait() != 0 or not destino.is_file() or destino.stat().st_size < 1000:
        raise ArquivoIlegivel(str(video))
