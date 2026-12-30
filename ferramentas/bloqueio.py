"""Reconhece quando a proteção do Windows bloqueou uma parte do Transcritor.

Usa só o que já vem no Python, porque também roda antes das bibliotecas existirem.
"""

import ctypes
import re
import subprocess
import time
from pathlib import PureWindowsPath

# Números que o Windows usa quando o Controle de Aplicativo ou uma regra bloqueia um arquivo.
CODIGOS = (4551, 4556, 4557, 4558, 4559, 1260, 577)
FRASES = re.compile(
    r"controle de aplicativo|application control|bloquead[oa] por uma pol[ií]tica|blocked by (group )?policy",
    re.IGNORECASE,
)


def _corrente(erro):
    """O erro e os que vieram antes dele: o bloqueio pode estar escondido atrás de outro."""
    vistos = []
    while erro is not None and erro not in vistos:
        vistos.append(erro)
        erro = erro.__cause__ or erro.__context__
    return vistos


def _eh_bloqueio(erro):
    if getattr(erro, "winerror", None) in CODIGOS:
        return True
    texto = str(erro)
    if FRASES.search(texto):
        return True
    # A frase muda com o idioma do Windows, então comparamos também com a frase dele.
    frases = (ctypes.FormatError(codigo).strip().rstrip(".") for codigo in CODIGOS)
    return isinstance(erro, (ImportError, OSError)) and any(f and f in texto for f in frases)


def _arquivo_no_registro_do_windows():
    """O Windows anota o que bloqueou. Procura o último arquivo da .venv no minuto anterior."""
    filtro = ("*[System[(EventID=3077 or EventID=3033) and "
              "TimeCreated[timediff(@SystemTime)<=60000]]]")
    time.sleep(1)  # dá tempo de o Windows anotar
    try:
        saida = subprocess.run(
            ["wevtutil", "qe", "Microsoft-Windows-CodeIntegrity/Operational",
             f"/q:{filtro}", "/rd:true", "/f:xml", "/c:20"],
            capture_output=True, timeout=15,
        ).stdout.decode("utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError):
        return None
    for caminho in re.findall(r"<Data Name='File Name'>(.*?)</Data>", saida):
        if "\\.venv\\" in caminho.lower():
            return PureWindowsPath(caminho).name
    return None


def arquivo_bloqueado(erro, caminho_conhecido=None):
    """Devolve o nome do arquivo bloqueado, ou None se o erro não for um bloqueio."""
    corrente = _corrente(erro)
    if not any(_eh_bloqueio(item) for item in corrente):
        return None
    nome = _arquivo_no_registro_do_windows()
    if nome:
        return nome
    for item in corrente:
        caminho = getattr(item, "path", None) or getattr(item, "filename", None)
        if caminho:
            return PureWindowsPath(str(caminho)).name
    if caminho_conhecido:
        return PureWindowsPath(str(caminho_conhecido)).name
    return "o Windows não informou o nome"


def explicar(arquivo):
    return (
        "A proteção do Windows bloqueou uma parte do Transcritor.\n"
        "Não foi um erro seu.\n\n"
        f"Arquivo bloqueado: {arquivo}\n\n"
        "Tire um print desta tela e mande para o suporte do curso.\n"
        "Não precisa mudar nada no computador."
    )
