import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';

/**
 * Local Cloudflare D1 emulator backed by Node's built-in `node:sqlite` (`DatabaseSync`).
 * Executes real SQLite migrations (`migrations/0001_init.sql`) and enforces SQL constraints.
 */
export class SqliteD1Database {
  constructor(dbPath = ':memory:') {
    this.sqlite = new DatabaseSync(dbPath);
    this.sqlite.exec('PRAGMA foreign_keys = ON;');
  }

  applyMigrationFile(sqlFilePath) {
    const sql = readFileSync(sqlFilePath, 'utf-8');
    this.sqlite.exec(sql);
  }

  prepare(sql) {
    const sqlite = this.sqlite;
    const makeBound = (params) => ({
      bind(...nextParams) {
        return makeBound(nextParams);
      },
      async first() {
        const stmt = sqlite.prepare(sql);
        const row = stmt.get(...params);
        return row ? { ...row } : null;
      },
      async all() {
        const stmt = sqlite.prepare(sql);
        const rows = stmt.all(...params);
        return { results: rows.map((r) => ({ ...r })) };
      },
      async run() {
        const stmt = sqlite.prepare(sql);
        const info = stmt.run(...params);
        return {
          success: true,
          meta: { changes: Number(info?.changes ?? 0) },
        };
      },
    });
    return makeBound([]);
  }

  close() {
    this.sqlite.close();
  }
}
