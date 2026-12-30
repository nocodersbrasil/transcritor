"""Compara os modelos do Whisper: tempo, memória e erros contra um texto conferido.

Uso: python medir_modelos.py medir <áudio> <pasta de resultados> [núcleos]
     python medir_modelos.py tabela <gabarito.txt> <pasta de resultados>
Mede um modelo por vez, cada um em seu próprio processo, para um não atrapalhar o outro.
"""

import ctypes
import difflib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "back"))

import transcricao  # noqa: E402

NUMEROS = {"8": "oito", "3": "três", "2": "dois", "1": "um"}


class Memoria(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("falhas", ctypes.c_ulong)] + [
        (nome, ctypes.c_size_t) for nome in
        ("pico_ram", "ram", "a", "b", "c", "d", "reservada", "pico_reservada")]


def pico_de_memoria_gb():
    dados = Memoria()
    dados.cb = ctypes.sizeof(dados)
    ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess()), ctypes.byref(dados), dados.cb)
    return max(dados.pico_ram, dados.pico_reservada) / 1024**3


def medir_um(nome, audio, nucleos, saida):
    from faster_whisper import WhisperModel

    # Usa só alguns núcleos de verdade (cada núcleo aparece como dois no Windows).
    mascara = sum(1 << (2 * n) | 1 << (2 * n + 1) for n in range(nucleos))
    ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.c_size_t(mascara))
    pasta = transcricao.baixar_modelo(nome)
    inicio = time.perf_counter()
    modelo = WhisperModel(str(pasta), device="cpu", compute_type="int8", cpu_threads=nucleos)
    abrir = time.perf_counter() - inicio
    inicio = time.perf_counter()
    resultado = transcricao.transcrever(modelo, audio)
    resultado.update(modelo=nome, nucleos=nucleos, abrir=abrir,
                     tempo=time.perf_counter() - inicio, memoria=pico_de_memoria_gb())
    Path(saida).write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")


def palavras_de(texto):
    texto = re.sub(r"(\d)[.,](\d)", r"\1ponto\2", texto.lower())
    return [NUMEROS.get(p, p) for p in re.findall(r"\w+", texto)]


def comparar(certo, obtido):
    """Conta palavras trocadas, faltando e sobrando pelo menor número de correções."""
    n, m = len(certo), len(obtido)
    custo = [[i + j if not i or not j else 0 for j in range(m + 1)] for i in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            custo[i][j] = min(custo[i-1][j-1] + (certo[i-1] != obtido[j-1]),
                              custo[i-1][j] + 1, custo[i][j-1] + 1)
    exemplos = [(" ".join(certo[a:b]), " ".join(obtido[c:d])) for tipo, a, b, c, d in
                difflib.SequenceMatcher(None, certo, obtido, autojunk=False).get_opcodes()
                if tipo != "equal"]
    return custo[n][m], exemplos


def tabela(gabarito, pasta):
    certo = palavras_de(Path(gabarito).read_text(encoding="utf-8-sig"))
    print(f"Gabarito: {len(certo)} palavras")
    for arquivo in sorted(Path(pasta).glob("*.json")):
        r = json.loads(arquivo.read_text(encoding="utf-8"))
        erros, exemplos = comparar(certo, palavras_de(" ".join(t["texto"] for t in r["trechos"])))
        print(f"\n{r['modelo']} com {r['nucleos']} núcleos: {r['tempo']:.0f} s "
              f"({r['tempo'] / r['duracao'] * 60:.0f} s por minuto de áudio), abre em {r['abrir']:.1f} s, "
              f"memória {r['memoria']:.1f} GB, erros {erros} ({100 * erros / len(certo):.1f}%)")
        for esperado, veio in exemplos:
            print(f"   falou [{esperado}]  escreveu [{veio}]")


def main():
    if sys.argv[1] == "um":
        medir_um(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5])
    elif sys.argv[1] == "tabela":
        tabela(sys.argv[2], sys.argv[3])
    else:
        audio, pasta = sys.argv[2], Path(sys.argv[3])
        nucleos = sys.argv[4] if len(sys.argv) > 4 else "4"
        pasta.mkdir(parents=True, exist_ok=True)
        for nome in transcricao.MODELOS:
            subprocess.run([sys.executable, "-X", "utf8", __file__, "um", nome, audio, nucleos,
                            str(pasta / f"{nome}-{nucleos}.json")], check=True)
            print(f"{nome} medido", flush=True)


if __name__ == "__main__":
    main()
