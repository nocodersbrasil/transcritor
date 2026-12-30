"""Peça: BANCO. Tudo que lê e grava o histórico fica aqui.

O histórico é um arquivo só, o transcritor.db, nesta mesma pasta.
"""

import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

PASTA = Path(__file__).resolve().parent
ARQUIVO = PASTA / "transcritor.db"
POR_PAGINA = 50
TERMINADAS = ("pronto", "erro", "cancelada", "interrompida")
SEPARADOR = "\x1f"  # fica entre o nome e o texto, para a busca não juntar o fim de um com o começo do outro
LETRAS_EM_VOLTA = 70  # quanto do texto aparece antes e depois do que foi encontrado


@contextmanager
def _conexao(espera=10):
    """Abre o banco. Se algo falhar no meio, nada do que estava sendo gravado fica pela metade."""
    conexao = sqlite3.connect(ARQUIVO, timeout=espera)
    try:
        conexao.row_factory = sqlite3.Row
        conexao.execute("PRAGMA foreign_keys = ON")   # excluir leva trechos e palavras junto
        conexao.execute("PRAGMA secure_delete = ON")  # o texto excluído some mesmo do arquivo
        with conexao:
            yield conexao
    finally:
        conexao.close()


def preparar():
    """Cria as tabelas na primeira vez. O que estava em andamento quando o app fechou vira 'interrompida'."""
    with _conexao() as banco:
        banco.executescript((PASTA / "esquema.sql").read_text(encoding="utf-8"))
        _marcar_interrompidas(banco)


def _marcar_interrompidas(banco):
    banco.execute(f"UPDATE transcricoes SET status = 'interrompida' WHERE status NOT IN {TERMINADAS}")


# ---------- Gravar ----------

def criar(nome, qualidade, modelo):
    nome = unicodedata.normalize("NFC", nome)
    with _conexao() as banco:
        # Só existe uma transcrição por vez: o que ainda constava em andamento foi abandonado.
        _marcar_interrompidas(banco)
        return banco.execute(
            "INSERT INTO transcricoes (nome_arquivo, criado_em, qualidade, modelo, status, texto_busca) "
            "VALUES (?, ?, ?, ?, 'na_fila', ?)",
            (nome, datetime.now().isoformat(" ", "seconds"), qualidade, modelo, simplificar(nome)),
        ).lastrowid


def atualizar(codigo, status, progresso=0, duracao=None, mensagem=None):
    # Se outro programa estiver usando o banco, um aviso de progresso não pode atrasar a transcrição.
    with _conexao(espera=10 if status in TERMINADAS else 0.3) as banco:
        banco.execute(
            "UPDATE transcricoes SET status = ?, progresso = ?, mensagem_erro = ?, "
            "duracao_seg = COALESCE(?, duracao_seg) WHERE id = ?",
            (status, progresso, mensagem, duracao, codigo))


def concluir(codigo, duracao, trechos, paragrafos):
    """Grava texto, trechos e palavras de uma vez só: ou entra tudo, ou não entra nada."""
    texto = unicodedata.normalize("NFC", "\n".join(paragrafos))
    with _conexao() as banco:
        nome = banco.execute("SELECT nome_arquivo FROM transcricoes WHERE id = ?", (codigo,)).fetchone()[0]
        for ordem, trecho in enumerate(trechos):
            trecho_id = banco.execute(
                "INSERT INTO trechos (transcricao_id, ordem, inicio, fim, texto) VALUES (?, ?, ?, ?, ?)",
                (codigo, ordem, trecho["inicio"], trecho["fim"], trecho["texto"])).lastrowid
            banco.executemany(
                "INSERT INTO palavras (trecho_id, ordem, inicio, fim, palavra, confianca) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [(trecho_id, n, p["inicio"], p["fim"], p["palavra"], p["confianca"])
                 for n, p in enumerate(trecho["palavras"])])
        banco.execute(
            "UPDATE transcricoes SET status = 'pronto', progresso = 100, mensagem_erro = NULL, "
            "duracao_seg = ?, texto = ?, texto_busca = ? WHERE id = ?",
            (duracao, texto, simplificar(nome) + SEPARADOR + simplificar(texto), codigo))


def excluir(codigo):
    """Apaga o registro do histórico. O arquivo original do usuário não é tocado."""
    with _conexao() as banco:
        return banco.execute(f"DELETE FROM transcricoes WHERE id = ? AND status IN {TERMINADAS}",
                             (codigo,)).rowcount == 1


# ---------- Ler ----------

def abrir(codigo):
    """Devolve a transcrição com todos os trechos e palavras, ou None."""
    with _conexao() as banco:
        linha = banco.execute("SELECT * FROM transcricoes WHERE id = ?", (codigo,)).fetchone()
        if not linha:
            return None
        trechos = {t["id"]: {**dict(t), "palavras": []} for t in banco.execute(
            "SELECT id, inicio, fim, texto FROM trechos WHERE transcricao_id = ? ORDER BY ordem", (codigo,))}
        for p in banco.execute(
                "SELECT p.trecho_id, p.inicio, p.fim, p.palavra, p.confianca FROM palavras p "
                "JOIN trechos t ON t.id = p.trecho_id WHERE t.transcricao_id = ? "
                "ORDER BY t.ordem, p.ordem", (codigo,)):
            trechos[p["trecho_id"]]["palavras"].append(dict(p))
        return {**dict(linha), "trechos": list(trechos.values())}


def listar(busca="", pular=0):
    """Do mais novo para o mais antigo. Com busca, procura no nome e no texto."""
    busca = " ".join(simplificar(busca).split())
    filtro, valores = ("WHERE instr(texto_busca, ?) > 0", [busca]) if busca else ("", [])
    # O texto pode ser enorme: só é lido quando há busca, para mostrar o trecho encontrado.
    texto = "texto, texto_busca," if busca else ""
    with _conexao() as banco:
        total = banco.execute(f"SELECT count(*) FROM transcricoes {filtro}", valores).fetchone()[0]
        linhas = banco.execute(
            f"SELECT id, nome_arquivo, criado_em, duracao_seg, qualidade, {texto} status, progresso, "
            f"mensagem_erro FROM transcricoes {filtro} ORDER BY criado_em DESC, id DESC LIMIT ? OFFSET ?",
            [*valores, POR_PAGINA, pular]).fetchall()
    itens = []
    for linha in linhas:
        item = dict(linha)
        nome = item.pop("nome_arquivo")
        item["nome"] = _destacar(nome, simplificar(nome), busca) or [[nome, False]]
        if busca:
            texto_original = item.pop("texto")
            simples = item.pop("texto_busca")[len(simplificar(nome)) + 1:]
            item["encontrado"] = _destacar(texto_original, simples, busca, LETRAS_EM_VOLTA)
        itens.append(item)
    return {"total": total, "itens": itens}


# ---------- Busca sem acento ----------

def simplificar(texto):
    """'AÇÃO' vira 'acao'. É o que permite achar uma palavra digitada sem acento."""
    separado = unicodedata.normalize("NFD", texto.lower())
    return "".join(" " if letra.isspace() else letra
                   for letra in separado if not unicodedata.combining(letra))


def _destacar(original, simples, busca, em_volta=None):
    """Divide o texto em pedaços [texto, destacado]. Devolve None se a busca não aparece nele."""
    onde = simples.find(busca) if busca else -1
    if onde < 0:
        return None
    inicio, fim = onde, onde + len(busca)
    if len(simples) != len(original):  # raro: letras que mudam de tamanho sem o acento
        posicoes = [n for n, letra in enumerate(original) for _ in simplificar(letra)]
        inicio, fim = posicoes[inicio], posicoes[fim - 1] + 1
    antes, depois = 0, len(original)
    if em_volta:
        if inicio > em_volta:
            antes = original.find(" ", inicio - em_volta, inicio) + 1 or inicio - em_volta
        if fim + em_volta < len(original):
            corte = original.rfind(" ", fim, fim + em_volta)
            depois = corte if corte > 0 else fim + em_volta
    return [
        [("… " if antes else "") + original[antes:inicio], False],
        [original[inicio:fim], True],
        [original[fim:depois] + (" …" if depois < len(original) else ""), False],
    ]
