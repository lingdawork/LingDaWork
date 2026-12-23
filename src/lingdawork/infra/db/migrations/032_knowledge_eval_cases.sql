-- Retrieval evaluation cases: one saved question and its expected chunks.
CREATE TABLE IF NOT EXISTS knowledge_eval_cases (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  eval_case_id TEXT NOT NULL UNIQUE,
  tenant_id TEXT NOT NULL DEFAULT 'default',
  kb_id TEXT NOT NULL,
  query TEXT NOT NULL,
  expected_chunk_ids TEXT NOT NULL DEFAULT '[]',
  note TEXT NOT NULL DEFAULT '',
  k INTEGER NOT NULL DEFAULT 5,
  include_graph INTEGER NOT NULL DEFAULT 1,
  created_by INTEGER,
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_knowledge_eval_cases_kb ON knowledge_eval_cases(kb_id);
UPDATE _schema_version SET version = 32;
