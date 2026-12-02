import Database from "better-sqlite3";
import fs from "node:fs";
import path from "node:path";
import { withStatementCache } from "../lib/stmtCache";

/**
 * Leitura SOMENTE LEITURA do warehouse FP&A gerado pelo motor Python
 * (data-platform/warehouse/fpa.db). A API nunca recalcula números: serve snapshots
 * publicados (imutáveis, com run_id).
 */
export const FPA_DB_PATH = path.resolve(
  __dirname,
  "../../",
  process.env.FPA_DB_PATH ?? "../../data-platform/warehouse/fpa.db"
);

export const CASE_IDS = ["lab_omni_brl", "olist_brl", "uci_gbp", "cvm_public_brl"] as const;
export type CaseId = (typeof CASE_IDS)[number];

export const SNAPSHOT_KEYS = [
  "meta", "overview", "pnl", "budget", "forecast", "variance", "profitability", "campaigns",
  "closing", "alerts", "quality", "statements", "benchmark", "projection",
] as const;
export type SnapshotKey = (typeof SNAPSHOT_KEYS)[number];

export function isCaseId(v: unknown): v is CaseId {
  return typeof v === "string" && (CASE_IDS as readonly string[]).includes(v);
}
export function isSnapshotKey(v: unknown): v is SnapshotKey {
  return typeof v === "string" && (SNAPSHOT_KEYS as readonly string[]).includes(v);
}

let db: Database.Database | null = null;

export class FpaUnavailable extends Error {}

export function getFpaDb(): Database.Database {
  if (db) return db;
  if (!fs.existsSync(FPA_DB_PATH)) {
    throw new FpaUnavailable("Warehouse FP&A ainda não gerado. Rode: python data-platform/fpa/cli.py build --case all");
  }
  db = withStatementCache(new Database(FPA_DB_PATH, { readonly: true, fileMustExist: true }));
  return db;
}

/** Fecha a conexão (usado após um rebuild, para enxergar o arquivo novo). */
export function resetFpaDb() {
  db?.close();
  db = null;
}

export interface SnapshotRow {
  run_id: string;
  created_at: string;
  origin: string;
  payload: unknown;
}

// Snapshots publicados são imutáveis: o payload parseado pode ser cacheado por run_id + chave.
const payloadCache = new Map<string, unknown>();

export function getSnapshot(caseId: CaseId, key: SnapshotKey): SnapshotRow | null {
  const head = getFpaDb()
    .prepare(
      `SELECT s.run_id, r.created_at, s.origin
         FROM fact_metric_snapshot s JOIN fpa_run r USING (run_id)
        WHERE s.case_id = ? AND s.snapshot_key = ? AND r.status = 'published'
        ORDER BY r.created_at DESC LIMIT 1`
    )
    .get(caseId, key) as { run_id: string; created_at: string; origin: string } | undefined;
  if (!head) return null;
  const ck = `${head.run_id}:${key}`;
  if (!payloadCache.has(ck)) {
    const row = getFpaDb()
      .prepare("SELECT payload_json FROM fact_metric_snapshot WHERE run_id = ? AND snapshot_key = ?")
      .get(head.run_id, key) as { payload_json: string };
    if (payloadCache.size > 200) payloadCache.clear();
    payloadCache.set(ck, JSON.parse(row.payload_json));
  }
  return { ...head, payload: payloadCache.get(ck) };
}

export function listCases() {
  const d = getFpaDb();
  const cases = d.prepare("SELECT case_id, label, currency, base_origin, notes FROM dim_case").all() as any[];
  const runs = d
    .prepare(
      `SELECT case_id, run_id, created_at, status, dataset_hash, policy_version, code_version, cutoff, currency
         FROM fpa_run r WHERE created_at = (SELECT MAX(created_at) FROM fpa_run r2 WHERE r2.case_id = r.case_id AND r2.status = 'published')`
    )
    .all() as any[];
  const byCase = new Map(runs.map((r) => [r.case_id, r]));
  return cases.map((c) => {
    const meta = byCase.has(c.case_id) ? getSnapshot(c.case_id, "meta") : null;
    const m = (meta?.payload ?? {}) as any;
    return {
      ...c,
      latest_run: byCase.get(c.case_id) ?? null,
      badge: m.badge ?? null,
      periods: m.periods ?? null,
      cutoff: m.cutoff ?? null,
      mode: m.mode ?? null,
      limitations: m.limitations ?? [],
      dimensions_available: m.dimensions_available ?? [],
    };
  });
}

export function listRuns(caseId: CaseId) {
  const d = getFpaDb();
  const runs = d
    .prepare("SELECT run_id, created_at, status, dataset_hash, policy_version, code_version, cutoff, duration_s FROM fpa_run WHERE case_id = ? ORDER BY created_at DESC LIMIT 50")
    .all(caseId);
  return runs;
}

export function qualityChecks(runId: string) {
  return getFpaDb().prepare("SELECT check_id, name, severity, status, observed, expected FROM fpa_quality_check WHERE run_id = ?").all(runId);
}

export function sources(caseId: CaseId) {
  const d = getFpaDb();
  return {
    sources: d.prepare("SELECT source_id, url, license, status, fetched_at FROM dim_source WHERE case_id = ?").all(caseId),
    provenance: d.prepare("SELECT metric, origin, inputs, note FROM dim_metric_provenance WHERE case_id = ?").all(caseId),
  };
}

export function planVersions(caseId: CaseId) {
  return getFpaDb()
    .prepare("SELECT version_id, kind, fiscal_year, status, created_by, created_at, approved_by, approved_at, assumptions_json FROM plan_version WHERE case_id = ?")
    .all(caseId);
}
