"""Peça: BACK. Faz uma transcrição em um processo separado do app.

Por ser separado, pode ser cancelado na hora, em qualquer etapa, sem derrubar o app.
Conversa com o app por linhas de texto (JSON) e se encerra se o app fechar.
"""

import ctypes
import json
import os
import shutil
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path


def avisar(**dados):
    try:
        print(json.dumps(dados, ensure_ascii=False), flush=True)
    except OSError:
        time.sleep(60)  # o app fechou: espera o vigia apagar as cópias e encerrar tudo


class _Limites(ctypes.Structure):
    _fields_ = [("tempo_processo", ctypes.c_int64), ("tempo_grupo", ctypes.c_int64),
                ("opcoes", wintypes.DWORD), ("minimo", ctypes.c_size_t), ("maximo", ctypes.c_size_t),
                ("processos", wintypes.DWORD), ("afinidade", ctypes.c_size_t),
                ("prioridade", wintypes.DWORD), ("agenda", wintypes.DWORD),
                ("contadores", ctypes.c_uint64 * 6), ("memoria", ctypes.c_size_t * 4)]


def levar_o_ffmpeg_junto():
    """Põe este processo num grupo do Windows que é encerrado por inteiro.

    O FFmpeg é outro processo. Sem isto, ele continuaria rodando sozinho depois de um cancelamento.
    """
    windows = ctypes.WinDLL("kernel32", use_last_error=True)
    windows.CreateJobObjectW.restype = wintypes.HANDLE
    windows.GetCurrentProcess.restype = wintypes.HANDLE
    windows.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    windows.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    grupo = windows.CreateJobObjectW(None, None)
    limites = _Limites(opcoes=0x2000)  # encerrar todos quando este processo acabar
    if not (windows.SetInformationJobObject(grupo, 9, ctypes.byref(limites), ctypes.sizeof(limites))
            and windows.AssignProcessToJobObject(grupo, windows.GetCurrentProcess())):
        raise ctypes.WinError(ctypes.get_last_error())


def encerrar_junto_com_o_app(numero_do_app, copia):
    """Vigia o app. Se ele fechar, para o FFmpeg, apaga as cópias temporárias e termina também."""
    import audio
    windows = ctypes.WinDLL("kernel32")
    windows.OpenProcess.restype = ctypes.c_void_p
    app = windows.OpenProcess(0x00100000, False, numero_do_app)  # só permissão para esperar
    if app:
        windows.WaitForSingleObject(ctypes.c_void_p(app), 0xFFFFFFFF)
    if audio.em_uso and audio.em_uso.poll() is None:
        audio.em_uso.kill()
    # Um arquivo ainda aberto não pode ser apagado: tenta por até 10 segundos.
    # Se não der, o app apaga quando for aberto de novo.
    for _ in range(50):
        for sobra in copia.parent.glob(f"{copia.stem}*"):
            try:
                sobra.unlink()
            except OSError:
                pass
        if not list(copia.parent.glob(f"{copia.stem}*")):
            break
        time.sleep(0.2)
    os._exit(1)


def separar_audio(video, audio, mensagens):
    """Tira o som do vídeo e já apaga a cópia do vídeo, que é a parte pesada."""
    duracao = audio.ler_dados(video)
    necessario = int((duracao or 0) * 32000)  # o som extraído ocupa 32 mil bytes por segundo
    if shutil.disk_usage(video.parent).free < necessario + 200 * 1024**2:
        avisar(etapa="erro", mensagem=mensagens.SEM_ESPACO.format(gb=necessario // 1024**3 + 1))
        return None
    destino = video.with_name(f"{video.stem}-audio.wav")
    audio.extrair_audio(video, destino, duracao,
                        lambda porcento: avisar(etapa="preparando_audio", porcento=porcento))
    video.unlink(missing_ok=True)
    return str(destino)


def main():
    threading.Thread(target=encerrar_junto_com_o_app, args=(int(sys.argv[3]), Path(sys.argv[1])),
                     daemon=True).start()
    arquivo, qualidade = sys.argv[1], sys.argv[2]
    etapa = "preparando_audio"
    import audio
    import mensagens
    try:
        levar_o_ffmpeg_junto()
        import transcricao

        nome = transcricao.QUALIDADES[qualidade]
        if not transcricao.modelo_ja_baixado(nome):
            etapa = "baixando_modelo"
            total = transcricao.tamanho_do_modelo(nome)
            avisar(etapa=etapa, porcento=0, baixado=0, total=total)
            if shutil.disk_usage(transcricao.PASTA_MODELOS.parent).free < total + 500 * 1024**2:
                avisar(etapa="erro", mensagem=mensagens.SEM_ESPACO.format(gb=round(total / 1024**3) + 1))
                return
            ultimo = 0.0

            def ao_baixar(baixado, total):
                nonlocal ultimo
                if time.monotonic() - ultimo > 0.4 or baixado == total:
                    ultimo = time.monotonic()
                    avisar(etapa="baixando_modelo", porcento=100 * baixado // total,
                           baixado=baixado, total=total)

            transcricao.baixar_modelo(nome, ao_baixar)

        etapa = "preparando_audio"
        avisar(etapa=etapa, porcento=None)
        if mensagens.eh_video(arquivo):
            arquivo = separar_audio(Path(arquivo), audio, mensagens)
            if not arquivo:
                return
            avisar(etapa=etapa, porcento=None)
        etapa = "abrindo_modelo"
        modelo = transcricao.carregar_modelo(nome)
        etapa = "preparando_audio"

        def ao_comecar(duracao):
            nonlocal etapa
            etapa = "transcrevendo"
            avisar(etapa=etapa, porcento=0, duracao=duracao)

        resultado = transcricao.transcrever(
            modelo, arquivo,
            ao_avancar=lambda porcento, trecho: avisar(etapa="transcrevendo", porcento=porcento),
            ao_comecar=ao_comecar,
        )
        if resultado["trechos"]:
            avisar(etapa="pronto", porcento=100, resultado=resultado)
        elif resultado["duracao"] < 0.1:  # o arquivo abriu, mas não tinha som nenhum dentro
            avisar(etapa="erro", mensagem=mensagens.AUDIO_ILEGIVEL)
        else:
            avisar(etapa="erro", mensagem=mensagens.SEM_FALA)
    except Exception as erro:
        avisar(etapa="erro", mensagem=mensagens.explicar_erro(erro, etapa),
               detalhe=f"{type(erro).__name__}: {erro}")


if __name__ == "__main__":
    main()
