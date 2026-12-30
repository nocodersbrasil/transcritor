"""Guarda e recupera uma cópia do histórico do Transcritor. Uso: copia.py guardar | recuperar"""
import json, sqlite3, sys, urllib.request
from datetime import datetime
from pathlib import Path
AQUI = Path(__file__).resolve().parent
BANCO, COPIAS = AQUI / "banco" / "transcritor.db", AQUI / "copias"

def quantas(arquivo):
    con = sqlite3.connect(f"file:{arquivo.as_posix()}?mode=ro", uri=True)
    try:
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise sqlite3.DatabaseError("arquivo com defeito")
        return con.execute("SELECT count(*) FROM transcricoes").fetchone()[0]
    finally:
        con.close()

def copiar(de, para):
    a, b = sqlite3.connect(f"file:{de.as_posix()}?mode=ro", uri=True), sqlite3.connect(para)
    try: a.backup(b)
    finally: a.close(); b.close()

def ligado():
    """Pergunta às portas que o Transcritor usa se ele está aberto nesta pasta."""
    for porta in range(5151, 5161):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/estado", timeout=1) as r:
                if json.load(r).get("pasta") == str(AQUI): return True
        except (OSError, ValueError, AttributeError): pass
    return False

def nome(prefixo): return COPIAS / f"{prefixo}-{datetime.now():%Y-%m-%d-%Hh%Mm%S}.db"

def guardar():
    COPIAS.mkdir(exist_ok=True); novo = nome("historico"); copiar(BANCO, novo)
    print(f"\n  Cópia pronta: {novo.name}\n  Textos dentro dela: {quantas(novo)}\n\n  Está na pasta copias. Leve esse arquivo para fora deste computador.")

def recuperar():
    if ligado(): sys.exit("\n  Feche o Transcritor antes de recuperar.")
    lista = sorted(COPIAS.glob("historico-*.db"))
    if not lista: sys.exit("\n  Não achei nenhuma cópia na pasta copias.")
    ultima = lista[-1]; total = quantas(ultima)
    if BANCO.exists():
        antes = nome("antes-de-recuperar"); copiar(BANCO, antes); print(f"\n  O histórico de agora foi guardado em: {antes.name}")
    copiar(ultima, BANCO)
    print(f"\n  Recuperado de: {ultima.name}\n  Textos no histórico: {quantas(BANCO)} de {total}\n\n  Abra o Transcritor e confira.")

if __name__ == "__main__":
    if not (AQUI / "back").is_dir(): sys.exit("\n  Coloque estes arquivos dentro da pasta do Transcritor.")
    try: {"guardar": guardar, "recuperar": recuperar}[sys.argv[1]]()
    except sqlite3.Error as erro: sys.exit(f"\n  Não consegui ler o banco: {erro}. Nada foi mudado.")
