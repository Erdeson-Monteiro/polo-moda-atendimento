-- Estrutura do banco de dados (SQLite) – projeto físico derivado da Figura 10.
-- Composição  -> ON DELETE CASCADE (variações, imagens, mensagens, registro de recebimento)
-- Associação  -> ON DELETE RESTRICT (produto consultado em atendimento não pode ser excluído – RF07)

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS usuarios (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nome        TEXT    NOT NULL,
    login       TEXT    NOT NULL UNIQUE,
    senha_hash  TEXT    NOT NULL,
    perfil      TEXT    NOT NULL CHECK (perfil IN ('ADMINISTRADOR', 'ATENDENTE', 'GESTOR')),
    ativo       INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))
);

CREATE TABLE IF NOT EXISTS produtos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo          TEXT    NOT NULL UNIQUE,
    nome            TEXT    NOT NULL,
    descricao       TEXT    NOT NULL DEFAULT '',
    preco_centavos  INTEGER NOT NULL CHECK (preco_centavos > 0),
    disponibilidade TEXT    NOT NULL CHECK (disponibilidade IN ('DISPONIVEL', 'BAIXO_ESTOQUE', 'INDISPONIVEL')),
    publicado       INTEGER NOT NULL DEFAULT 0 CHECK (publicado IN (0, 1))
);

CREATE TABLE IF NOT EXISTS variacoes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id      INTEGER NOT NULL REFERENCES produtos (id) ON DELETE CASCADE,
    tamanho         TEXT    NOT NULL,
    cor             TEXT    NOT NULL,
    disponibilidade TEXT    NOT NULL CHECK (disponibilidade IN ('DISPONIVEL', 'BAIXO_ESTOQUE', 'INDISPONIVEL')),
    UNIQUE (produto_id, tamanho, cor)
);

CREATE TABLE IF NOT EXISTS imagens (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id      INTEGER NOT NULL REFERENCES produtos (id) ON DELETE CASCADE,
    arquivo         TEXT    NOT NULL,
    ordem_exibicao  INTEGER NOT NULL CHECK (ordem_exibicao >= 1),
    UNIQUE (produto_id, arquivo)
);

CREATE TABLE IF NOT EXISTS clientes (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    numero_whatsapp  TEXT NOT NULL UNIQUE,
    nome             TEXT
);

CREATE TABLE IF NOT EXISTS atendimentos (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id             INTEGER NOT NULL REFERENCES clientes (id) ON DELETE RESTRICT,
    inicio                 TEXT    NOT NULL,
    fim                    TEXT,
    status                 TEXT    NOT NULL,
    motivo                 TEXT,
    responsavel_id         INTEGER REFERENCES usuarios (id) ON DELETE RESTRICT,
    codigo_nao_localizado  TEXT
);

CREATE INDEX IF NOT EXISTS idx_atendimentos_status ON atendimentos (status);
CREATE INDEX IF NOT EXISTS idx_atendimentos_inicio ON atendimentos (inicio);

-- Associação N:N "consultado em"
CREATE TABLE IF NOT EXISTS atendimento_produtos (
    atendimento_id  INTEGER NOT NULL REFERENCES atendimentos (id) ON DELETE CASCADE,
    produto_id      INTEGER NOT NULL REFERENCES produtos (id) ON DELETE RESTRICT,
    ordem           INTEGER NOT NULL,
    PRIMARY KEY (atendimento_id, produto_id)
);

CREATE TABLE IF NOT EXISTS mensagens (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    atendimento_id  INTEGER NOT NULL REFERENCES atendimentos (id) ON DELETE CASCADE,
    autor           TEXT    NOT NULL,
    texto           TEXT    NOT NULL,
    data_hora       TEXT    NOT NULL,
    automatica      INTEGER NOT NULL DEFAULT 0 CHECK (automatica IN (0, 1))
);

CREATE TABLE IF NOT EXISTS registros_recebimento (
    atendimento_id  INTEGER PRIMARY KEY REFERENCES atendimentos (id) ON DELETE CASCADE,
    tipo            TEXT    NOT NULL CHECK (tipo IN ('RETIRADA_LOJA', 'ENTREGA_LOJA')),
    data_hora       TEXT    NOT NULL,
    atendente_id    INTEGER NOT NULL REFERENCES usuarios (id) ON DELETE RESTRICT
);
