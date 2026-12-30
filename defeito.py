"""Planta (ou tira) o defeito da aula 5.02 no Transcritor. Não mexe nos textos guardados."""
import shutil
import sys
from pathlib import Path

pasta = Path(__file__).resolve().parent
alvo, copia = pasta / "back" / "servidor.py", pasta / "back" / "servidor.py.antes-da-aula"
certo = 'banco.listar(request.args.get("busca", "")[:200], pular)'
errado = 'banco.listar(request.args.get("pagina", "?")[:200], pular)'
if not alvo.exists():
    sys.exit("Coloque estes arquivos dentro da pasta do Transcritor, ao lado do abrir.bat.")
if sys.argv[1] == "tirar":
    if not copia.exists():
        sys.exit("O defeito não está plantado. Não há nada para tirar.")
    shutil.move(copia, alvo)
    sys.exit("Pronto. O Transcritor voltou ao que era. Feche e abra de novo.")
texto = alvo.read_bytes()
if copia.exists():
    sys.exit("O defeito já está plantado.")
if texto.count(certo.encode()) != 1:
    sys.exit("O seu Transcritor é diferente do da aula, então nada foi mudado. Acompanhe pelo vídeo.")
shutil.copy2(alvo, copia)
alvo.write_bytes(texto.replace(certo.encode(), errado.encode()))
sys.exit("Pronto, o defeito está plantado. Feche o Transcritor e abra de novo.")
