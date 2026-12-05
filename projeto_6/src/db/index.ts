import Database from "better-sqlite3";
import { drizzle, type BetterSQLite3Database } from "drizzle-orm/better-sqlite3";
import { count } from "drizzle-orm";
import fs from "node:fs";
import path from "node:path";
import * as schema from "./schema";

export type AppDatabase = BetterSQLite3Database<typeof schema>;

const DEFAULT_CATEGORIES: Array<typeof schema.categories.$inferInsert> = [
  { name: "Alimentação", type: "expense", color: "#ef4444", icon: "Utensils", monthlyBudgetCents: 120000 },
  { name: "Moradia", type: "expense", color: "#3b82f6", icon: "Home", monthlyBudgetCents: 250000 },
  { name: "Transporte", type: "expense", color: "#f59e0b", icon: "Car", monthlyBudgetCents: 60000 },
  { name: "Lazer", type: "expense", color: "#8b5cf6", icon: "Gamepad2", monthlyBudgetCents: 50000 },
  { name: "Saúde", type: "expense", color: "#10b981", icon: "HeartPulse", monthlyBudgetCents: 40000 },
  { name: "Educação", type: "expense", color: "#06b6d4", icon: "GraduationCap", monthlyBudgetCents: 50000 },
  { name: "Assinaturas", type: "expense", color: "#ec4899", icon: "Repeat", monthlyBudgetCents: 25000 },
  { name: "Outros Gastos", type: "expense", color: "#64748b", icon: "Tag", monthlyBudgetCents: null },
  { name: "Salário", type: "income", color: "#16a34a", icon: "Briefcase", monthlyBudgetCents: null },
  { name: "Freelance", type: "income", color: "#0d9488", icon: "Laptop", monthlyBudgetCents: null },
  { name: "Investimentos", type: "income", color: "#2563eb", icon: "TrendingUp", monthlyBudgetCents: null },
  { name: "Outras Receitas", type: "income", color: "#65a30d", icon: "PlusCircle", monthlyBudgetCents: null },
];

export function initSchema(sqlite: Database.Database) {
  sqlite.pragma("foreign_keys = ON");
  sqlite.exec(`
    CREATE TABLE IF NOT EXISTS categories (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
      color TEXT NOT NULL,
      icon TEXT NOT NULL,
      monthly_budget_cents INTEGER
    );

    CREATE TABLE IF NOT EXISTS recurrence_rules (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      description TEXT NOT NULL,
      amount_cents INTEGER NOT NULL,
      type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
      category_id INTEGER NOT NULL REFERENCES categories(id),
      frequency TEXT NOT NULL CHECK(frequency IN ('monthly', 'weekly', 'yearly')),
      start_date TEXT NOT NULL,
      end_date TEXT,
      active INTEGER NOT NULL DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS transactions (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      description TEXT NOT NULL,
      amount_cents INTEGER NOT NULL,
      type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
      date TEXT NOT NULL,
      category_id INTEGER NOT NULL REFERENCES categories(id),
      recurrence_rule_id INTEGER REFERENCES recurrence_rules(id),
      installment_group_id TEXT,
      installment_number INTEGER,
      total_installments INTEGER,
      created_at TEXT NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date);
    CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category_id);
  `);
}

export function seedDefaultCategories(db: AppDatabase) {
  const [{ value }] = db.select({ value: count() }).from(schema.categories).all();
  if (value === 0) {
    db.insert(schema.categories).values(DEFAULT_CATEGORIES).run();
  }
}

export function createTestDb(): { db: AppDatabase; sqlite: Database.Database } {
  const sqlite = new Database(":memory:");
  initSchema(sqlite);
  const db = drizzle(sqlite, { schema });
  seedDefaultCategories(db);
  return { db, sqlite };
}

let cachedDb: AppDatabase | null = null;

export function getDb(): AppDatabase {
  if (cachedDb) return cachedDb;
  const dataDir = path.join(process.cwd(), "data");
  if (!fs.existsSync(dataDir)) {
    fs.mkdirSync(dataDir, { recursive: true });
  }
  const dbPath = process.env.DATABASE_PATH || path.join(dataDir, "finances.db");
  const sqlite = new Database(dbPath);
  sqlite.pragma("journal_mode = WAL");
  initSchema(sqlite);
  const db = drizzle(sqlite, { schema });
  seedDefaultCategories(db);
  cachedDb = db;
  return db;
}

