-- Habilita extensão pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- ───────────────────────────────────────────────
-- Tabelas principais
-- ───────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS documents (
    id          SERIAL PRIMARY KEY,
    file_name   TEXT NOT NULL,
    file_path   TEXT NOT NULL,
    course      TEXT,
    subject     TEXT NOT NULL,
    doc_type    TEXT DEFAULT 'pdf',
    total_pages INT,
    indexed_at  TIMESTAMPTZ DEFAULT NOW(),
    checksum    TEXT UNIQUE NOT NULL
);

-- BGE-M3 = 1024 dimensões
CREATE TABLE IF NOT EXISTS chunks (
    id          SERIAL PRIMARY KEY,
    doc_id      INT REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INT NOT NULL,
    page_number INT,
    content     TEXT NOT NULL,
    embedding   VECTOR(1024),
    token_count INT,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- HNSW para busca rápida por cosseno
CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw
    ON chunks USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- Sessões e mensagens do chat
CREATE TABLE IF NOT EXISTS sessions (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    title      TEXT
);

CREATE TABLE IF NOT EXISTS messages (
    id         SERIAL PRIMARY KEY,
    session_id UUID REFERENCES sessions(id) ON DELETE CASCADE,
    role       TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content    TEXT NOT NULL,
    sources    JSONB,
    blocked_by TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- ───────────────────────────────────────────────
-- Usuários e permissões
-- ───────────────────────────────────────────────

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'rag_app') THEN
        CREATE USER rag_app WITH PASSWORD 'rag_app_pass';
    END IF;
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'rag_ingest') THEN
        CREATE USER rag_ingest WITH PASSWORD 'rag_ingest_pass';
    END IF;
END
$$;

-- rag_app: só leitura em documentos/chunks, leitura+escrita em sessões
GRANT CONNECT ON DATABASE ragdb TO rag_app;
GRANT USAGE ON SCHEMA public TO rag_app;
GRANT SELECT ON documents, chunks TO rag_app;
GRANT SELECT, INSERT ON sessions, messages TO rag_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO rag_app;

-- rag_ingest: poder completo (apenas para ingest.py)
GRANT CONNECT ON DATABASE ragdb TO rag_ingest;
GRANT ALL ON ALL TABLES IN SCHEMA public TO rag_ingest;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO rag_ingest;
GRANT USAGE ON SCHEMA public TO rag_ingest;
