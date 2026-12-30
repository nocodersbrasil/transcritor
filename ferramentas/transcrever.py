"""Transcreve um arquivo pelo terminal, ainda sem tela.

Uso: .venv\\Scripts\\python.exe ferramentas\\transcrever.py "C:\\pasta\\meu áudio.mp3" [rapida ou melhor]
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "back"))

import transcricao  # noqa: E402


def relogio(segundos):
    minutos, resto = divmod(segundos, 60)
    return f"{int(minutos):02d}:{resto:04.1f}"


def main():
    if len(sys.argv) < 2:
        print("Diga qual arquivo transcrever, entre aspas.")
        return 1
    arquivo = Path(sys.argv[1])
    qualidade = sys.argv[2].lower() if len(sys.argv) > 2 else "rapida"
    if not arquivo.is_file():
        print(f"Não encontrei o arquivo: {arquivo}")
        return 1
    if qualidade not in transcricao.QUALIDADES:
        print("A qualidade precisa ser: rapida ou melhor.")
        return 1
    nome = transcricao.QUALIDADES[qualidade]

    if not transcricao.modelo_ja_baixado(nome):
        print("Baixando o modelo (só na primeira vez)...", flush=True)
    modelo = transcricao.carregar_modelo(nome)
    print("Transcrevendo...", flush=True)
    inicio = time.perf_counter()
    resultado = transcricao.transcrever(
        modelo, arquivo,
        lambda porcento, trecho: print(
            f"{porcento:3d}%  [{relogio(trecho['inicio'])} - {relogio(trecho['fim'])}]  {trecho['texto']}",
            flush=True),
    )
    palavras = sum(len(trecho["palavras"]) for trecho in resultado["trechos"])
    print(f"Pronto: {len(resultado['trechos'])} trechos e {palavras} palavras "
          f"em {time.perf_counter() - inicio:.0f} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
