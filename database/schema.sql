-- ============================================================================
-- SCHEMA DO BANCO DE DADOS - POMBO TECH (SQLite)
-- ============================================================================
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS itens_pedido;
DROP TABLE IF EXISTS pedidos;
DROP TABLE IF EXISTS carrinho_itens;
DROP TABLE IF EXISTS trocas;
DROP TABLE IF EXISTS produtos;
DROP TABLE IF EXISTS categorias;
DROP TABLE IF EXISTS usuarios;

-- Tabela de Usuários (Clientes e Administradores)
CREATE TABLE usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabela de Categorias de Hardware e Periféricos
CREATE TABLE categorias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    nome TEXT NOT NULL,
    descricao TEXT NOT NULL,
    icone TEXT NOT NULL
);

-- Tabela de Produtos (Novos e Usados)
CREATE TABLE produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    descricao TEXT NOT NULL,
    categoria_slug TEXT NOT NULL,
    condicao TEXT NOT NULL CHECK (condicao IN ('novo', 'usado')),
    estado_detalhe TEXT NOT NULL,
    preco REAL NOT NULL CHECK (preco >= 0),
    estoque INTEGER NOT NULL DEFAULT 0 CHECK (estoque >= 0),
    imagem_url TEXT NOT NULL,
    especificacoes_json TEXT NOT NULL, -- JSON com atributos técnicos para filtro progressivo
    destaque INTEGER NOT NULL DEFAULT 1,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (categoria_slug) REFERENCES categorias(slug) ON DELETE RESTRICT
);

-- Tabela de Itens do Carrinho (vinculado a session_id para funcionar com ou sem login)
CREATE TABLE carrinho_itens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    usuario_id INTEGER,
    produto_id INTEGER NOT NULL,
    quantidade INTEGER NOT NULL DEFAULT 1 CHECK (quantidade > 0),
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL,
    FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE
);

-- Tabela de Pedidos Finalizados (Checkout Sandbox)
CREATE TABLE pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo_pedido TEXT NOT NULL UNIQUE,
    session_id TEXT NOT NULL,
    usuario_id INTEGER,
    cliente_nome TEXT NOT NULL,
    cliente_email TEXT NOT NULL,
    cliente_cpf TEXT NOT NULL,
    endereco_entrega TEXT NOT NULL,
    forma_pagamento TEXT NOT NULL CHECK (forma_pagamento IN ('pix', 'cartao', 'boleto')),
    parcelas INTEGER NOT NULL DEFAULT 1,
    subtotal REAL NOT NULL,
    desconto REAL NOT NULL DEFAULT 0,
    total REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmado',
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL
);

-- Tabela de Itens de cada Pedido
CREATE TABLE itens_pedido (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL,
    produto_id INTEGER NOT NULL,
    nome_produto TEXT NOT NULL,
    quantidade INTEGER NOT NULL,
    preco_unitario REAL NOT NULL,
    FOREIGN KEY (pedido_id) REFERENCES pedidos(id) ON DELETE CASCADE,
    FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE RESTRICT
);

-- Tabela de Solicitações de Troca (Escambo)
CREATE TABLE trocas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo_troca TEXT NOT NULL UNIQUE,
    session_id TEXT NOT NULL,
    usuario_id INTEGER,
    solicitante_nome TEXT NOT NULL,
    solicitante_contato TEXT NOT NULL,
    item_ofertado_nome TEXT NOT NULL,
    item_ofertado_categoria TEXT NOT NULL,
    item_ofertado_estado TEXT NOT NULL,
    item_ofertado_descricao TEXT NOT NULL,
    item_ofertado_foto TEXT,
    produto_desejado_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'em_analise', 'aceita', 'recusada')),
    observacao_loja TEXT DEFAULT 'Aguardando avaliação técnica da equipe Pombo Tech.',
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL,
    FOREIGN KEY (produto_desejado_id) REFERENCES produtos(id) ON DELETE RESTRICT
);

-- Índices para acelerar filtros e buscas na API
CREATE INDEX idx_produtos_categoria ON produtos(categoria_slug);
CREATE INDEX idx_produtos_condicao ON produtos(condicao);
CREATE INDEX idx_carrinho_session ON carrinho_itens(session_id);
CREATE INDEX idx_trocas_session ON trocas(session_id);
