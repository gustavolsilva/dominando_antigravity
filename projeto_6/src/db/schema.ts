import { sqliteTable, integer, text } from "drizzle-orm/sqlite-core";

export const categories = sqliteTable("categories", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  name: text("name").notNull(),
  type: text("type", { enum: ["income", "expense"] }).notNull(),
  color: text("color").notNull(),
  icon: text("icon").notNull(),
  monthlyBudgetCents: integer("monthly_budget_cents"),
});

export const recurrenceRules = sqliteTable("recurrence_rules", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  description: text("description").notNull(),
  amountCents: integer("amount_cents").notNull(),
  type: text("type", { enum: ["income", "expense"] }).notNull(),
  categoryId: integer("category_id")
    .notNull()
    .references(() => categories.id),
  frequency: text("frequency", { enum: ["monthly", "weekly", "yearly"] }).notNull(),
  startDate: text("start_date").notNull(),
  endDate: text("end_date"),
  active: integer("active", { mode: "boolean" }).notNull().default(true),
});

export const transactions = sqliteTable("transactions", {
  id: integer("id").primaryKey({ autoIncrement: true }),
  description: text("description").notNull(),
  amountCents: integer("amount_cents").notNull(),
  type: text("type", { enum: ["income", "expense"] }).notNull(),
  date: text("date").notNull(),
  categoryId: integer("category_id")
    .notNull()
    .references(() => categories.id),
  recurrenceRuleId: integer("recurrence_rule_id").references(() => recurrenceRules.id),
  installmentGroupId: text("installment_group_id"),
  installmentNumber: integer("installment_number"),
  totalInstallments: integer("total_installments"),
  createdAt: text("created_at").notNull(),
});

export type Category = typeof categories.$inferSelect;
export type NewCategory = typeof categories.$inferInsert;
export type RecurrenceRule = typeof recurrenceRules.$inferSelect;
export type Transaction = typeof transactions.$inferSelect;

