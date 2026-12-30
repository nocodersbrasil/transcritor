-- Peça: BANCO. As três tabelas do histórico. Só cria o que ainda não existe: nunca apaga nada.

CREATE TABLE IF NOT EXISTS transcricoes (
    id            INTEGER PRIMARY KEY,
    nome_arquivo  TEXT NOT NULL,
    criado_em     TEXT NOT NULL,      -- data e hora deste computador: 2026-12-26 14:30:00
    duracao_seg   REAL,
    qualidade     TEXT NOT NULL,      -- rapida ou melhor
    modelo        TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN (
                      'na_fila', 'baixando_modelo', 'preparando_audio', 'transcrevendo',
                      'pronto', 'erro', 'cancelada', 'interrompida')),
    progresso     INTEGER NOT NULL DEFAULT 0,
    mensagem_erro TEXT,
    texto         TEXT NOT NULL DEFAULT '',
    texto_busca   TEXT NOT NULL       -- nome e texto sem acento e em minúsculas
);

-- Cada trecho falado, com início e fim em segundos.
CREATE TABLE IF NOT EXISTS trechos (
    id             INTEGER PRIMARY KEY,
    transcricao_id INTEGER NOT NULL REFERENCES transcricoes(id) ON DELETE CASCADE,
    ordem          INTEGER NOT NULL,
    inicio         REAL NOT NULL,
    fim            REAL NOT NULL,
    texto          TEXT NOT NULL,
    UNIQUE (transcricao_id, ordem)
);

-- Cada palavra do trecho, com início e fim em segundos.
CREATE TABLE IF NOT EXISTS palavras (
    id        INTEGER PRIMARY KEY,
    trecho_id INTEGER NOT NULL REFERENCES trechos(id) ON DELETE CASCADE,
    ordem     INTEGER NOT NULL,
    inicio    REAL NOT NULL,
    fim       REAL NOT NULL,
    palavra   TEXT NOT NULL,
    confianca REAL,
    UNIQUE (trecho_id, ordem)
);
