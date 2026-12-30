"""Peça: BACK. Traduz os problemas para frases que qualquer pessoa entende."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ferramentas"))

import audio  # noqa: E402
import bloqueio  # noqa: E402

AUDIOS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".wma"}
VIDEOS = {".mp4", ".mov", ".mkv", ".avi", ".webm"}

FORMATO_NAO_ACEITO = (
    "Este tipo de arquivo não é aceito. Use um vídeo MP4, MOV, MKV, AVI ou WEBM, "
    "ou um áudio MP3, WAV, M4A, AAC, OGG, OPUS, FLAC ou WMA."
)
SEM_FFMPEG = (
    "Para transcrever vídeos falta o FFmpeg, o programa que separa o som da imagem. "
    "Feche o Transcritor, abra o instalar.bat e responda S quando ele perguntar do FFmpeg. "
    "Enquanto isso, os áudios continuam funcionando."
)
VIDEO_SEM_AUDIO = "Este vídeo não tem som, então não há o que transcrever. Confira se é o arquivo certo."
VIDEO_ILEGIVEL = (
    "Não consegui ler este vídeo. Ele pode estar corrompido ou incompleto. "
    "Tente abrir em um programa de vídeo; se não tocar, use outra cópia."
)
ARQUIVO_VAZIO = "Este arquivo está vazio. Talvez a cópia dele não tenha terminado. Confira e escolha outro."
ARQUIVO_GRANDE = (
    "Este arquivo passa de 4 GB, o limite do Transcritor. "
    "Divida em partes menores ou salve o vídeo com qualidade de imagem mais baixa."
)
OCUPADO = "Já existe uma transcrição em andamento. Espere terminar ou cancele antes de enviar outra."
SEM_ESPACO = "Falta espaço no disco. Libere pelo menos {gb} GB e envie o arquivo de novo."
SEM_FALA = "Não encontrei fala neste arquivo. Confira se é o arquivo certo e se dá para ouvir a voz."
AUDIO_ILEGIVEL = (
    "Não consegui ler o áudio deste arquivo. Ele pode estar corrompido ou incompleto. "
    "Tente abrir em um tocador de música; se não tocar, use outra cópia."
)
SEM_INTERNET = (
    "O download desta qualidade não terminou. Confira a internet e envie o arquivo de novo: "
    "o download continua de onde parou."
)
SEM_MEMORIA = (
    "Faltou memória no computador. Feche outros programas, como o navegador com muitas abas, "
    "e envie o arquivo de novo. Se continuar, use a qualidade Rápida."
)
NAO_GRAVOU = (
    "A transcrição terminou, mas não consegui salvar o texto no histórico. "
    "Veja se há espaço livre no disco e transcreva o arquivo de novo."
)
BANCO_COM_PROBLEMA = (
    "Não consegui abrir o histórico. Feche outros programas que estejam usando o arquivo "
    "transcritor.db, da pasta banco, e tente de novo. Se continuar, mande um print para o suporte "
    "do curso. Não apague esse arquivo: é nele que estão os seus textos."
)
FORA_DO_HISTORICO = "Esta transcrição não está mais no histórico. Ela pode ter sido excluída em outra aba do navegador."
PAROU = "A transcrição parou antes do fim. Feche outros programas para liberar memória e envie o arquivo de novo."


def conferir_nome(nome):
    """Devolve o aviso para o usuário, ou None se o arquivo puder ser enviado."""
    final = Path(nome).suffix.lower()
    return None if final in AUDIOS | VIDEOS else FORMATO_NAO_ACEITO


def eh_video(nome):
    return Path(nome).suffix.lower() in VIDEOS


def explicar_erro(erro, etapa):
    arquivo = bloqueio.arquivo_bloqueado(erro)
    if arquivo:
        return bloqueio.explicar(arquivo)
    if isinstance(erro, audio.SemFFmpeg):
        return SEM_FFMPEG
    if isinstance(erro, audio.SemAudio):
        return VIDEO_SEM_AUDIO
    if isinstance(erro, audio.ArquivoIlegivel):
        return VIDEO_ILEGIVEL
    if getattr(erro, "errno", None) == 28:  # disco cheio
        return SEM_ESPACO.format(gb=2)
    if etapa == "baixando_modelo":
        return SEM_INTERNET
    texto = str(erro).lower()
    if isinstance(erro, MemoryError) or "alloc" in texto or "memory" in texto:
        return SEM_MEMORIA
    if etapa == "preparando_audio":
        return AUDIO_ILEGIVEL
    return PAROU
