"""Segunda parte do instalar.bat: prepara tudo dentro da pasta do projeto.

Roda antes de as bibliotecas existirem, então usa só o que já vem no Python.
Pode rodar quantas vezes quiser: o que já está pronto é aproveitado.
"""

import os
import shutil
import subprocess
import sys
import winreg
from pathlib import Path

PROJETO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJETO / "back"))

import audio  # noqa: E402
import bloqueio  # noqa: E402

VENV = PROJETO / ".venv"
PYTHON_VENV = VENV / "Scripts" / "python.exe"
ESPACO_MINIMO_GB = 2
CAMINHO_MAXIMO = 100  # o Windows aceita 259 letras e as bibliotecas usam até 150


class Parar(Exception):
    """Algo que o aluno precisa resolver antes de continuar."""


def rodar(comando, **opcoes):
    """Roda um programa. Se a proteção do Windows impedir, explica em vez de quebrar."""
    try:
        return subprocess.run(comando, **opcoes)
    except OSError as erro:
        arquivo = bloqueio.arquivo_bloqueado(erro, comando[0])
        if arquivo:
            raise Parar(bloqueio.explicar(arquivo)) from erro
        raise


def titulo(numero, texto):
    print(f"\n[{numero}/5] {texto}", flush=True)


def perguntar(pergunta):
    while True:
        try:
            resposta = input(f"      {pergunta} (S/N): ").strip().lower()
        except EOFError:
            return False
        if resposta in ("s", "sim"):
            return True
        if resposta in ("n", "nao", "não"):
            return False
        print("      Digite S para sim ou N para não.")


def instalar_com_winget(codigo):
    winget = shutil.which("winget")
    if not winget:
        raise Parar(
            "O instalador de programas do Windows (winget) não foi encontrado.\n"
            "Abra a Microsoft Store, atualize o 'Instalador de Aplicativo' e tente de novo."
        )
    rodar([
        winget, "install", "--id", codigo, "-e", "--source", "winget",
        "--accept-package-agreements", "--accept-source-agreements",
    ])


def visual_cpp_instalado():
    chave = r"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, chave) as aberta:
            return winreg.QueryValueEx(aberta, "Installed")[0] == 1
    except OSError:
        return False


def conferir_pasta():
    if len(str(PROJETO)) > CAMINHO_MAXIMO:
        raise Parar(
            "O caminho desta pasta é comprido demais para o Windows:\n"
            f"{PROJETO}\n"
            "Mova a pasta para um lugar mais curto, como C:\\transcritor, e tente de novo."
        )
    livre = shutil.disk_usage(PROJETO).free / 1024**3
    if not PYTHON_VENV.exists() and livre < ESPACO_MINIMO_GB:
        raise Parar(
            f"Há só {livre:.1f} GB livres no disco e são necessários {ESPACO_MINIMO_GB} GB.\n"
            "Libere espaço e tente de novo."
        )


def preparar_visual_cpp():
    titulo(1, "Conferindo o Visual C++ Runtime")
    if visual_cpp_instalado():
        print("      Já está instalado.")
        return
    print("      É um pacote gratuito da Microsoft com peças que muitos programas usam.")
    print("      O Whisper, que transforma fala em texto, não abre sem ele.")
    print("      O Windows vai pedir sua autorização durante a instalação.")
    if not perguntar("Posso instalar o Visual C++ Runtime?"):
        raise Parar("Sem o Visual C++ Runtime o Transcritor não funciona.\n"
                    "Quando quiser instalar, abra o instalar.bat de novo.")
    instalar_com_winget("Microsoft.VCRedist.2015+.x64")
    if not visual_cpp_instalado():
        raise Parar("O Visual C++ Runtime não foi instalado.\n"
                    "Reinicie o computador e abra o instalar.bat de novo.")
    print("      Instalado.")


def preparar_ffmpeg():
    titulo(2, "Conferindo o FFmpeg")
    if audio.encontrar_programa("ffmpeg") and audio.encontrar_programa("ffprobe"):
        print("      Já está instalado.")
        return True
    print("      É um programa gratuito que lê vídeos e separa o áudio deles.")
    if perguntar("Posso instalar o FFmpeg?"):
        instalar_com_winget("Gyan.FFmpeg")
        if audio.encontrar_programa("ffmpeg") and audio.encontrar_programa("ffprobe"):
            print("      Instalado.")
            return True
    return False


def ambiente_funciona():
    if not PYTHON_VENV.exists():
        return False
    teste = "import sys, pip; sys.exit(sys.version_info[:2] != (3, 12))"
    try:
        return rodar([str(PYTHON_VENV), "-c", teste], capture_output=True).returncode == 0
    except OSError:
        return False


def preparar_ambiente():
    titulo(3, "Preparando o espaço do projeto (pasta .venv)")
    if ambiente_funciona():
        print("      Já está pronto.")
        return
    comando = [sys.executable, "-m", "venv", "--clear", str(VENV)]
    if rodar(comando).returncode != 0 or not ambiente_funciona():
        raise Parar("Não consegui criar a pasta .venv.\n"
                    "Feche o Transcritor, se estiver aberto, apague a pasta .venv,\n"
                    "que fica dentro da pasta do projeto, e abra o instalar.bat de novo.")
    print("      Pronto.")


def bibliotecas_prontas():
    """Compara o que está na .venv com as versões do requirements.txt."""
    linhas = (PROJETO / "requirements.txt").read_text(encoding="utf-8").splitlines()
    pedidas = [linha.strip() for linha in linhas if "==" in linha and not linha.startswith("#")]
    teste = (
        "import sys; from importlib.metadata import version\n"
        "for item in sys.argv[1:]:\n"
        "    nome, certa = item.split('==')\n"
        "    if version(nome) != certa: sys.exit(1)"
    )
    return rodar([str(PYTHON_VENV), "-c", teste, *pedidas], capture_output=True).returncode == 0


def instalar_bibliotecas():
    titulo(4, "Instalando as bibliotecas")
    if bibliotecas_prontas():
        print("      Já estão instaladas.")
        return
    print("      Na primeira vez demora alguns minutos. As linhas em inglês são normais.", flush=True)
    resultado = rodar([
        str(PYTHON_VENV), "-m", "pip", "install", "--disable-pip-version-check",
        "--only-binary=:all:", "-r", str(PROJETO / "requirements.txt"),
    ])
    if resultado.returncode != 0:
        raise Parar("As bibliotecas não foram instaladas.\n"
                    "Confira a internet e abra o instalar.bat de novo: ele continua de onde parou.")
    print("      Prontas.")


def testar_whisper():
    titulo(5, "Testando o Whisper neste computador")
    codigo = rodar([str(PYTHON_VENV), str(PROJETO / "ferramentas" / "verificar.py")]).returncode
    if codigo == 0:
        return
    if codigo == 6:  # verificar.py já explicou que foi a proteção do Windows
        raise Parar("O Transcritor não pode continuar por causa do bloqueio explicado acima.\n"
                    "Mande o print desta tela para o suporte do curso.")
    motivos = {
        3: "Uma biblioteca não abriu. Reinicie o computador e abra o instalar.bat de novo.\n"
           "Se continuar, apague a pasta .venv, que fica dentro da pasta do projeto, e tente outra vez.",
        4: "A parte que entende a fala não foi baixada.\n"
           "Confira a internet e abra o instalar.bat de novo: ele continua de onde parou.",
        5: "O Whisper não abriu. Feche outros programas para liberar memória e tente de novo.\n"
           "Se continuar, apague a pasta modelos e abra o instalar.bat outra vez.",
    }
    raise Parar(motivos.get(codigo, "O teste do Whisper parou antes do fim. "
                                    "Reinicie o computador e tente de novo."))


def main():
    os.chdir(PROJETO)
    try:
        conferir_pasta()
        preparar_visual_cpp()
        tem_ffmpeg = preparar_ffmpeg()
        preparar_ambiente()
        instalar_bibliotecas()
        testar_whisper()
    except Parar as aviso:
        print("\n" + "=" * 60)
        print("A INSTALAÇÃO PAROU\n")
        print(aviso)
        print("=" * 60)
        return 1
    except KeyboardInterrupt:
        print("\nInstalação interrompida. Abra o instalar.bat de novo para continuar.")
        return 1
    except Exception as erro:
        print("\n" + "=" * 60)
        print("A INSTALAÇÃO PAROU\n")
        print("Aconteceu algo que o instalador não esperava.\n"
              "Confira se há espaço livre no disco e abra o instalar.bat de novo.\n"
              "Se continuar, tire um print desta tela e mande para o suporte do curso.\n")
        print(f"Detalhe técnico: {type(erro).__name__}: {erro}")
        print("=" * 60)
        return 1

    print("\n" + "=" * 60)
    if tem_ffmpeg:
        print("TUDO PRONTO")
    else:
        print("QUASE TUDO PRONTO: falta o FFmpeg, necessário para os vídeos.")
        print("Quando quiser instalar, abra o instalar.bat de novo.")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
