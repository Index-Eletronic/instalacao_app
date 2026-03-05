PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS obra (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nome TEXT NOT NULL,
  local TEXT,
  status TEXT NOT NULL DEFAULT 'ativa', -- ativa, concluida, pausada
  prioridade INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS produto (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sku TEXT NOT NULL UNIQUE,
  descricao TEXT,
  lead_time_uteis INTEGER NOT NULL DEFAULT 10
);

CREATE TABLE IF NOT EXISTS item (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  qr_code TEXT NOT NULL UNIQUE,
  obra_id INTEGER NOT NULL,
  produto_id INTEGER NOT NULL,
  status TEXT NOT NULL, -- a_produzir, em_producao, pronto_instalar, instalado
  data_inicio_producao TEXT, -- YYYY-MM-DD
  data_real_fim_producao TEXT, -- YYYY-MM-DD
  data_real_instalado TEXT, -- YYYY-MM-DD
  obs TEXT,
  FOREIGN KEY (obra_id) REFERENCES obra(id),
  FOREIGN KEY (produto_id) REFERENCES produto(id)
);

CREATE TABLE IF NOT EXISTS equipe (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nome TEXT NOT NULL UNIQUE,
  ativa INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS equipe_obra (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  equipe_id INTEGER NOT NULL,
  obra_id INTEGER NOT NULL,
  data_inicio TEXT NOT NULL, -- YYYY-MM-DD
  data_fim TEXT,            -- YYYY-MM-DD (NULL = ainda alocada)
  dias_por_item REAL NOT NULL DEFAULT 3.5, -- 3 a 4, usar média 3.5
  FOREIGN KEY (equipe_id) REFERENCES equipe(id),
  FOREIGN KEY (obra_id) REFERENCES obra(id)
);

CREATE INDEX IF NOT EXISTS idx_item_obra_status ON item(obra_id, status);
CREATE INDEX IF NOT EXISTS idx_item_prod_status ON item(produto_id, status);
CREATE INDEX IF NOT EXISTS idx_equipe_obra_obra ON equipe_obra(obra_id);