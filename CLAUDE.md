# Transcritor

App local que transforma áudio e vídeo em texto. Projeto 1 de um curso para quem **não programa**.

## Regras
- Windows 10/11 nativo. Nada de WSL, Docker ou comando de Linux.
- Sempre CPU (`device="cpu"`, `compute_type="int8"`), mesmo que exista placa de vídeo.
- Python 3.12 na `.venv` da pasta. Versões fixas em `requirements.txt`.
- O app só responde neste PC (127.0.0.1). Sem login, serviço pago ou chave de API.
- Qualidade "Rápida" usa o modelo `small`, que o instalador já baixa, e "Melhor" usa o `turbo`. Nome de modelo não aparece na tela.
- Sempre transcreve em português. Guarda só texto e tempos: a cópia do arquivo é apagada ao fim.
- Nunca alterar nem apagar o arquivo original do usuário.
- Precisa funcionar com espaço e acento no nome de pastas e arquivos.
- Textos para o usuário em português do Brasil, simples, dizendo o que aconteceu e o que fazer. Sem emoji.
- Antes de instalar um programa no Windows, explicar o que é e pedir OK.

## Onde fica cada peça
- `front/`: a tela (HTML, CSS e JavaScript simples, sem framework)
- `back/`: o que trabalha por trás (Python com Flask, Whisper e FFmpeg)
- `banco/`: o histórico (SQLite)
- `ferramentas/`: instalação, conferência, transcrição pelo terminal e medição dos modelos

As pastas `front/` e `banco/` aparecem nas etapas em que são construídas.

## Fora do escopo
Tradução, resumo com IA, separar quem fala, microfone, editar o texto, vários arquivos juntos. Se faltar algo, perguntar antes de criar.

## Etapas
Uma por vez: aula-4-02, 4-03, 4-04, 4-05, 4-06, 4-08 e, por último, 4-07-extra em outra branch.
Antes de criar a tag, provar que ela instala e roda sozinha, do zero, por `git clone`.
Parar e esperar OK.

## Cuidados
- A transcrição roda em `back/trabalhador.py`, um processo separado, para poder ser cancelada na hora. Ele não pode ler a entrada padrão (stdin): isso trava as bibliotecas no Windows.
- O download dos modelos é nosso (`back/transcricao.py`), porque o do Hugging Face não continua de onde parou.
- O FFmpeg roda como outro processo. Cancelar ou fechar o app encerra ele junto (grupo de processos em `back/trabalhador.py`), e o próprio trabalhador apaga as cópias temporárias.
- O histórico é o arquivo `banco/transcritor.db`, fora do git. Nenhuma ferramenta pode apagar nem recriar esse arquivo.
- O texto é gravado no banco antes de a tela mostrar "Pronto" (`back/tarefas.py`). Se a gravação falhar, a tela mostra erro.
- Áudio comum não depende do FFmpeg; só vídeo.
- A versão pronta chega ao aluno por `git clone`, não por ZIP: o Windows pode bloquear o `.bat` de um ZIP baixado.
- Bloqueio da proteção do Windows (`ferramentas/bloqueio.py`): dizer o arquivo e pedir print ao suporte. Nunca mandar reiniciar, apagar pasta ou desligar a proteção.
- `.bat` só com letras sem acento e fim de linha do Windows (CRLF). As mensagens com acento ficam no Python.
- `ferramentas/preparar.py` roda antes das bibliotecas existirem: usar só o que já vem no Python.
