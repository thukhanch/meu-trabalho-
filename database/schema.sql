-- ============================================================
-- Schema da Salgaderia — execute no banco: salgaderia
-- ============================================================

CREATE TABLE IF NOT EXISTS clientes (
    id            SERIAL PRIMARY KEY,
    telefone      VARCHAR(20) UNIQUE NOT NULL,
    nome          VARCHAR(100),
    criado_em     TIMESTAMP DEFAULT NOW(),
    atualizado_em TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pedidos (
    id              SERIAL PRIMARY KEY,
    cliente_id      INT REFERENCES clientes(id) ON DELETE CASCADE,
    produto         VARCHAR(50) NOT NULL,
    quantidade      INT NOT NULL CHECK (quantidade >= 25),
    valor_total     DECIMAL(10,2),
    data_retirada   TIMESTAMP NOT NULL,
    status          VARCHAR(20) DEFAULT 'pendente'
                        CHECK (status IN ('pendente','confirmado','pronto','retirado','cancelado')),
    google_event_id VARCHAR(100),
    observacoes     TEXT,
    criado_em       TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sessoes (
    id                   SERIAL PRIMARY KEY,
    cliente_id           INT UNIQUE REFERENCES clientes(id) ON DELETE CASCADE,
    historico            JSONB DEFAULT '[]',
    estado               VARCHAR(50) DEFAULT 'inicio',
    pedido_em_andamento  JSONB,
    atualizado_em        TIMESTAMP DEFAULT NOW()
);

-- Controle de chats pausados (dono assumiu o atendimento)
CREATE TABLE IF NOT EXISTS paused_chats (
    telefone   VARCHAR(20) PRIMARY KEY,
    resume_at  TIMESTAMP
);

CREATE TABLE IF NOT EXISTS config_negocio (
    chave     VARCHAR(100) PRIMARY KEY,
    valor     TEXT NOT NULL,
    descricao VARCHAR(200)
);

CREATE INDEX IF NOT EXISTS idx_clientes_telefone ON clientes(telefone);
CREATE INDEX IF NOT EXISTS idx_pedidos_cliente   ON pedidos(cliente_id);
CREATE INDEX IF NOT EXISTS idx_pedidos_status    ON pedidos(status);
CREATE INDEX IF NOT EXISTS idx_pedidos_data      ON pedidos(data_retirada);
