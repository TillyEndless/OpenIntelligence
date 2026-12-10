-- Open Intelligence V0.1 logical persistence schema (PostgreSQL).
-- Deploy only when moving beyond ChatGPT Project file-backed experiments.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE research_missions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  topic TEXT NOT NULL,
  config JSONB NOT NULL DEFAULT '{}'::jsonb,
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('active','paused','archived')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE research_sessions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  mission_id UUID REFERENCES research_missions(id) ON DELETE SET NULL,
  research_question TEXT NOT NULL,
  time_scope_start DATE,
  time_scope_end DATE,
  status TEXT NOT NULL DEFAULT 'running'
    CHECK (status IN ('running','completed','failed','stopped')),
  stop_reason TEXT,
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at TIMESTAMPTZ
);

CREATE TABLE search_queries (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id UUID NOT NULL REFERENCES research_sessions(id) ON DELETE CASCADE,
  platform TEXT NOT NULL CHECK (platform IN
    ('google','reddit','x','hacker_news','github','arxiv','xiaohongshu','zhihu','quora')),
  query TEXT NOT NULL,
  round_number SMALLINT NOT NULL CHECK (round_number BETWEEN 1 AND 5),
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending','success','partial','empty','blocked','auth_required','unsupported','error')),
  result_count INTEGER NOT NULL DEFAULT 0 CHECK (result_count >= 0),
  error_message TEXT,
  executed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  platform TEXT NOT NULL CHECK (platform IN
    ('google','reddit','x','hacker_news','github','arxiv','xiaohongshu','zhihu','quora')),
  url TEXT NOT NULL,
  canonical_url TEXT,
  title TEXT,
  author TEXT,
  published_at TIMESTAMPTZ,
  collected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  content TEXT,
  content_hash TEXT,
  access_status TEXT NOT NULL DEFAULT 'metadata_only'
    CHECK (access_status IN ('metadata_only','snippet_only','partial_text_read','full_text_read','blocked','auth_required')),
  independence_group TEXT,
  retention_policy TEXT NOT NULL DEFAULT 'metadata_only',
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  UNIQUE(platform, url)
);

CREATE TABLE session_documents (
  session_id UUID NOT NULL REFERENCES research_sessions(id) ON DELETE CASCADE,
  document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  discovery_round SMALLINT,
  relevance_score REAL,
  PRIMARY KEY(session_id, document_id)
);

CREATE TABLE entities (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  canonical_name TEXT NOT NULL,
  entity_type TEXT NOT NULL CHECK (entity_type IN
    ('organization','person','product','technology','paper','repository','event','location','other')),
  aliases TEXT[] NOT NULL DEFAULT '{}',
  description TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(canonical_name, entity_type)
);

CREATE TABLE document_entities (
  document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
  mention_context TEXT,
  PRIMARY KEY(document_id, entity_id)
);

CREATE TABLE entity_relations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
  target_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
  relation_type TEXT NOT NULL,
  evidence_document_id UUID REFERENCES documents(id) ON DELETE SET NULL,
  confidence REAL CHECK (confidence BETWEEN 0 AND 1),
  CHECK (source_entity_id <> target_entity_id)
);

CREATE TABLE claims (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id UUID NOT NULL REFERENCES research_sessions(id) ON DELETE CASCADE,
  claim_text TEXT NOT NULL,
  claim_type TEXT NOT NULL DEFAULT 'fact'
    CHECK (claim_type IN ('fact','trend','opinion','prediction','rumor','inference')),
  confidence REAL CHECK (confidence BETWEEN 0 AND 1),
  verification_status TEXT NOT NULL DEFAULT 'unverified'
    CHECK (verification_status IN ('unverified','supported','contradicted','mixed','insufficient_evidence')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE evidence (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  claim_id UUID NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
  document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  stance TEXT NOT NULL CHECK (stance IN ('supports','contradicts','contextualizes','neutral')),
  excerpt TEXT,
  reasoning TEXT,
  source_quality TEXT NOT NULL DEFAULT 'unknown'
    CHECK (source_quality IN ('primary','official','first_hand','secondary','anecdotal','unknown')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(claim_id, document_id, stance)
);

CREATE TABLE user_feedback (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id UUID REFERENCES research_sessions(id) ON DELETE SET NULL,
  document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
  claim_id UUID REFERENCES claims(id) ON DELETE CASCADE,
  feedback_type TEXT NOT NULL,
  note TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (document_id IS NOT NULL OR claim_id IS NOT NULL)
);

CREATE TABLE knowledge (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  topic TEXT NOT NULL,
  content TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'unread'
    CHECK (status IN ('unread','read','understood','accepted','disputed','superseded')),
  source_ids UUID[] NOT NULL DEFAULT '{}',
  session_id UUID REFERENCES research_sessions(id) ON DELETE SET NULL,
  supersedes_id UUID REFERENCES knowledge(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_queries_session_round ON search_queries(session_id, round_number);
CREATE INDEX idx_documents_platform_date ON documents(platform, published_at DESC);
CREATE INDEX idx_documents_hash ON documents(content_hash);
CREATE INDEX idx_session_documents_session ON session_documents(session_id);
CREATE INDEX idx_claims_session_status ON claims(session_id, verification_status);
CREATE INDEX idx_evidence_claim ON evidence(claim_id);
CREATE INDEX idx_entity_relations_source ON entity_relations(source_entity_id);
CREATE INDEX idx_knowledge_topic_status ON knowledge(topic, status);
