"""Peça: BACK. Controla a transcrição em andamento: uma por vez, com cancelamento."""

import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

PROJETO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJETO / "banco"))

import banco  # noqa: E402
import legendas  # noqa: E402
import mensagens  # noqa: E402
from modelos import QUALIDADES  # noqa: E402

TEMPORARIOS = PROJETO / "temporarios"
EM_ANDAMENTO = ("recebendo", "baixando_modelo", "preparando_audio", "transcrevendo")


class Ocupado(Exception):
    pass


def apagar(caminho):
    """Apaga a cópia temporária. O Windows pode demorar um instante para soltar o arquivo."""
    for _ in range(25):
        try:
            caminho.unlink(missing_ok=True)
            return
        except PermissionError:
            time.sleep(0.2)


def apagar_copias(arquivo):
    """Apaga a cópia enviada e o áudio extraído dela, que tem o mesmo começo de nome."""
    for sobra in TEMPORARIOS.glob(f"{arquivo.stem}*"):
        apagar(sobra)


def limpar_temporarios():
    TEMPORARIOS.mkdir(exist_ok=True)
    for sobra in TEMPORARIOS.iterdir():
        if sobra.is_file():
            apagar(sobra)


class Tarefas:
    def __init__(self):
        self._trava = threading.Lock()
        self._tarefa = None
        self._processo = None
        self._leitor = None
        self._gravado = 0  # última porcentagem gravada no banco

    def estado(self):
        with self._trava:
            if not self._tarefa:
                return {"etapa": "nenhuma"}
            tarefa = {chave: valor for chave, valor in self._tarefa.items()
                      if chave not in ("inicio", "fim")}
            tarefa["decorrido"] = round((self._tarefa["fim"] or time.monotonic()) - self._tarefa["inicio"])
            return tarefa

    def reservar(self, nome, qualidade):
        with self._trava:
            if self._tarefa and self._tarefa["etapa"] in EM_ANDAMENTO:
                raise Ocupado
            codigo = uuid.uuid4().hex
            registro = banco.criar(nome, qualidade, QUALIDADES[qualidade])
            self._tarefa = {"id": codigo, "transcricao": registro, "nome": nome, "qualidade": qualidade, "etapa": "recebendo",
                            "porcento": None, "baixou_modelo": False,
                            "inicio": time.monotonic(), "fim": None}
            self._processo = self._leitor = None
            return codigo

    def continua(self, codigo):
        with self._trava:
            return bool(self._tarefa and self._tarefa["id"] == codigo
                        and self._tarefa["etapa"] in EM_ANDAMENTO)

    def _gravar(self, dados):
        """Grava no banco antes de a tela saber da novidade. 'Pronto' só aparece com o texto salvo."""
        registro, etapa = self._tarefa["transcricao"], dados["etapa"]
        resultado = dados.pop("resultado", None)
        try:
            if etapa == "pronto":
                banco.concluir(registro, resultado["duracao"], resultado["trechos"],
                               legendas.paragrafos(resultado["trechos"]))
            elif etapa != self._tarefa["etapa"] or (dados.get("porcento") or 0) >= self._gravado + 5:
                self._gravado = dados.get("porcento") or 0
                banco.atualizar(registro, etapa, self._gravado, dados.get("duracao"), dados.get("mensagem"))
        except (sqlite3.Error, OSError):
            if etapa == "pronto":
                dados.update(etapa="erro", mensagem=mensagens.NAO_GRAVOU)
                try:
                    banco.atualizar(registro, "erro", mensagem=mensagens.NAO_GRAVOU)
                except (sqlite3.Error, OSError):
                    pass  # ao abrir o app de novo, este registro vira "interrompida"

    def _atualizar(self, codigo, dados):
        with self._trava:
            if (self._tarefa and self._tarefa["id"] == codigo
                    and self._tarefa["etapa"] in EM_ANDAMENTO):
                self._gravar(dados)
                self._tarefa.update(dados)
                if dados["etapa"] == "baixando_modelo":
                    self._tarefa["baixou_modelo"] = True
                if dados["etapa"] not in EM_ANDAMENTO:
                    self._tarefa["fim"] = time.monotonic()

    def falhar(self, codigo, mensagem):
        self._atualizar(codigo, {"etapa": "erro", "mensagem": mensagem})

    def comecar(self, codigo, arquivo):
        with self._trava:
            if self._tarefa["id"] != codigo or self._tarefa["etapa"] != "recebendo":
                cancelada = True
            else:
                cancelada = False
                self._tarefa["etapa"] = "preparando_audio"
                self._processo = subprocess.Popen(
                    [sys.executable, "-X", "utf8", str(Path(__file__).with_name("trabalhador.py")),
                     str(arquivo), self._tarefa["qualidade"], str(os.getpid())],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    # Sem janela própria: assim ele ainda consegue apagar as cópias se fecharem a janela do app.
                    creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW,
                )
                self._leitor = threading.Thread(
                    target=self._acompanhar, args=(codigo, self._processo, arquivo), daemon=True)
                self._leitor.start()
        if cancelada:
            apagar(arquivo)

    def _acompanhar(self, codigo, processo, arquivo):
        for linha in processo.stdout:
            try:
                dados = json.loads(linha)
            except ValueError:
                continue
            if dados["etapa"] not in EM_ANDAMENTO:
                apagar_copias(arquivo)
            self._atualizar(codigo, dados)
        processo.wait()
        apagar_copias(arquivo)
        self.falhar(codigo, mensagens.PAROU)  # só vale se ainda estava em andamento

    def cancelar(self):
        with self._trava:
            if not self._tarefa or self._tarefa["etapa"] not in EM_ANDAMENTO:
                return False
            self._gravar({"etapa": "cancelada"})
            self._tarefa.update(etapa="cancelada", fim=time.monotonic())
            processo, leitor = self._processo, self._leitor
        if processo:
            processo.kill()
            leitor.join(timeout=10)
        return True

    def esquecer(self, registro):
        """A transcrição foi excluída do histórico: a tela não deve mais tentar mostrar ela."""
        with self._trava:
            if (self._tarefa and self._tarefa["transcricao"] == registro
                    and self._tarefa["etapa"] not in EM_ANDAMENTO):
                self._tarefa = None

    def limpar(self):
        with self._trava:
            if self._tarefa and self._tarefa["etapa"] in EM_ANDAMENTO:
                raise Ocupado
            self._tarefa = None
