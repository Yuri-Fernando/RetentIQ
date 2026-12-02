import Database from "better-sqlite3";
import fs from "node:fs";
import path from "node:path";
import { withStatementCache } from "../lib/stmtCache";

/**
 * Estado GRAVÁVEL do workflow FP&A (apps/api/data/fpa_state.db, git-ignored):
 * versões de budget criadas na interface, eventos de auditoria, fechamentos,
 * ajustes propostos, ações de business partnering e jobs. Nenhum número
 * financeiro é calculado aqui — resultados vêm do motor Python (jobs).
 */
const STATE_PATH = path.resolve(__dirname, "../../", process.env.FPA_STATE_DB_PATH ?? "data/fpa_state.db");

let db: Database.Database | null = null;

const SCHEMA = `
CREATE TABLE IF NOT EXISTS budget_versions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  case_id TEXT NOT NULL,
  name TEXT NOT NULL,
  base_version TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('draft','submitted','approved','locked','rejected')),
  overrides_json TEXT NOT NULL,
  result_json TEXT,
  result_run_job INTEGER,
  revision_of INTEGER,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS trg_budget_locked_immutable BEFORE UPDATE ON budget_versions
WHEN OLD.status IN ('approved','locked') AND (NEW.overrides_json <> OLD.overrides_json OR COALESCE(NEW.result_json,'') <> COALESCE(OLD.result_json,''))
BEGIN SELECT RAISE(ABORT, 'versão aprovada/travada é imutável'); END;
CREATE TRIGGER IF NOT EXISTS trg_budget_locked_status BEFORE UPDATE OF status ON budget_versions
WHEN OLD.status = 'locked'
BEGIN SELECT RAISE(ABORT, 'versão travada não muda de estado'); END;
CREATE TRIGGER IF NOT EXISTS trg_budget_no_delete BEFORE DELETE ON budget_versions
BEGIN SELECT RAISE(ABORT, 'versões não são apagadas (trilha de auditoria)'); END;

CREATE TABLE IF NOT EXISTS audit_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  entity TEXT NOT NULL,            -- budget | close | action | adjustment
  entity_id TEXT NOT NULL,
  event TEXT NOT NULL,
  from_status TEXT,
  to_status TEXT,
  actor TEXT NOT NULL,
  role TEXT NOT NULL,
  detail_json TEXT,
  created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS trg_audit_append_only_u BEFORE UPDATE ON audit_events
BEGIN SELECT RAISE(ABORT, 'trilha de auditoria é append-only'); END;
CREATE TRIGGER IF NOT EXISTS trg_audit_append_only_d BEFORE DELETE ON audit_events
BEGIN SELECT RAISE(ABORT, 'trilha de auditoria é append-only'); END;

CREATE TABLE IF NOT EXISTS close_runs (
  case_id TEXT NOT NULL,
  period TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('open','validating','reconciled','closed')),
  last_check_json TEXT,
  updated_by TEXT,
  updated_at TEXT,
  PRIMARY KEY (case_id, period)
);

CREATE TABLE IF NOT EXISTS close_adjustments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  case_id TEXT NOT NULL,
  period TEXT NOT NULL,
  account_code TEXT NOT NULL,
  debit_cents INTEGER NOT NULL CHECK (debit_cents >= 0),
  credit_cents INTEGER NOT NULL CHECK (credit_cents >= 0),
  reason TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('proposed','approved','rejected')),
  author TEXT NOT NULL,
  approved_by TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS actions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  case_id TEXT NOT NULL,
  kpi TEXT NOT NULL,
  period TEXT,
  title TEXT NOT NULL,
  hypothesis TEXT,
  confirmed_cause TEXT,
  owner TEXT,
  due_date TEXT,
  status TEXT NOT NULL CHECK (status IN ('aberta','em_andamento','concluida','cancelada')),
  impact_estimated_cents INTEGER,
  impact_actual_cents INTEGER,
  evidence TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS action_comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  action_id INTEGER NOT NULL,
  author TEXT NOT NULL,
  message TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('queued','running','succeeded','failed')),
  idempotency_key TEXT UNIQUE,
  payload_json TEXT NOT NULL,
  result_json TEXT,
  error TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  finished_at TEXT,
  duration_ms INTEGER
);
`;

export function getStateDb(): Database.Database {
  if (db) return db;
  fs.mkdirSync(path.dirname(STATE_PATH), { recursive: true });
  db = new Database(STATE_PATH);
  db.pragma("journal_mode = DELETE");
  db.exec(SCHEMA);
  db = withStatementCache(db);
  return db;
}

/** Para testes: banco em memória isolado. */
export function useStateDb(database: Database.Database) {
  database.exec(SCHEMA);
  db = withStatementCache(database);
}

export const now = () => new Date().toISOString();

export function audit(entity: string, entityId: string | number, event: string, actor: { email: string; role: string },
  fromStatus?: string | null, toStatus?: string | null, detail?: unknown) {
  getStateDb()
    .prepare("INSERT INTO audit_events (entity, entity_id, event, from_status, to_status, actor, role, detail_json, created_at) VALUES (?,?,?,?,?,?,?,?,?)")
    .run(entity, String(entityId), event, fromStatus ?? null, toStatus ?? null, actor.email, actor.role,
      detail === undefined ? null : JSON.stringify(detail), now());
}

export function events(entity: string, entityId: string | number) {
  return getStateDb()
    .prepare("SELECT event, from_status, to_status, actor, role, detail_json, created_at FROM audit_events WHERE entity = ? AND entity_id = ? ORDER BY id")
    .all(entity, String(entityId));
}
