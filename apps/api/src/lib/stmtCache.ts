import type Database from "better-sqlite3";

/**
 * Memoiza `db.prepare(sql)` por instância. Motivo (bug real, 2026-11-30): no Node 24 com
 * better-sqlite3 11.10, criar um Statement por requisição e deixá-lo para o GC derrubou o
 * processo com `Assertion failed: (env) != nullptr` em `node::RemoveEnvironmentCleanupHook`
 * durante o benchmark de latência. Reutilizar statements elimina os objetos nativos
 * descartáveis. Statements do better-sqlite3 são reutilizáveis: os parâmetros vão em
 * run/get/all, nunca no SQL (nenhuma interpolação de entrada do usuário).
 */
export function withStatementCache(db: Database.Database): Database.Database {
  const cache = new Map<string, Database.Statement>();
  const original = db.prepare.bind(db);
  (db as any).prepare = (sql: string) => {
    let s = cache.get(sql);
    if (!s) {
      s = original(sql);
      cache.set(sql, s);
    }
    return s;
  };
  return db;
}
