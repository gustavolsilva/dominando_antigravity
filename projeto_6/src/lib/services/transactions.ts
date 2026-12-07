import { and, desc, eq, gte, like, lte } from "drizzle-orm";
import crypto from "node:crypto";
import type { AppDatabase } from "@/db";
import { categories, recurrenceRules, transactions } from "@/db/schema";
import {
  addMonths,
  getCurrentYearMonth,
  getMonthRange,
  materializeRecurrencesForRange,
  splitAmountIntoInstallments,
} from "@/lib/finance";

export interface TransactionWithCategory {
  id: number;
  description: string;
  amountCents: number;
  type: "income" | "expense";
  date: string;
  categoryId: number;
  categoryName: string;
  categoryColor: string;
  categoryIcon: string;
  recurrenceRuleId: number | null;
  installmentGroupId: string | null;
  installmentNumber: number | null;
  totalInstallments: number | null;
  createdAt: string;
}

export function listTransactions(
  db: AppDatabase,
  filters: {
    month?: string | null;
    categoryId?: number | null;
    type?: "income" | "expense" | null;
    search?: string | null;
  }
): TransactionWithCategory[] {
  const month = filters.month || getCurrentYearMonth();
  const { start, end } = getMonthRange(month);

  materializeRecurrencesForRange(db, start, end);

  const conditions = [gte(transactions.date, start), lte(transactions.date, end)];
  if (filters.categoryId) {
    conditions.push(eq(transactions.categoryId, filters.categoryId));
  }
  if (filters.type) {
    conditions.push(eq(transactions.type, filters.type));
  }
  if (filters.search && filters.search.trim()) {
    conditions.push(like(transactions.description, `%${filters.search.trim()}%`));
  }

  return db
    .select({
      id: transactions.id,
      description: transactions.description,
      amountCents: transactions.amountCents,
      type: transactions.type,
      date: transactions.date,
      categoryId: transactions.categoryId,
      categoryName: categories.name,
      categoryColor: categories.color,
      categoryIcon: categories.icon,
      recurrenceRuleId: transactions.recurrenceRuleId,
      installmentGroupId: transactions.installmentGroupId,
      installmentNumber: transactions.installmentNumber,
      totalInstallments: transactions.totalInstallments,
      createdAt: transactions.createdAt,
    })
    .from(transactions)
    .innerJoin(categories, eq(transactions.categoryId, categories.id))
    .where(and(...conditions))
    .orderBy(desc(transactions.date), desc(transactions.id))
    .all();
}

export function createTransaction(
  db: AppDatabase,
  input: {
    description: string;
    amountCents: number;
    type: "income" | "expense";
    date: string;
    categoryId: number;
    totalInstallments?: number;
    installmentMode?: "total" | "per_installment";
    isRecurring?: boolean;
    frequency?: "monthly" | "weekly" | "yearly";
    endDate?: string | null;
  }
) {
  const category = db
    .select()
    .from(categories)
    .where(eq(categories.id, input.categoryId))
    .get();
  if (!category) {
    throw new Error("CATEGORY_NOT_FOUND");
  }

  const nowIso = new Date().toISOString();

  if (input.isRecurring) {
    const rule = db
      .insert(recurrenceRules)
      .values({
        description: input.description,
        amountCents: input.amountCents,
        type: input.type,
        categoryId: input.categoryId,
        frequency: input.frequency ?? "monthly",
        startDate: input.date,
        endDate: input.endDate ?? null,
        active: true,
      })
      .returning()
      .get();

    const txMonth = input.date.slice(0, 7);
    const currentMonth = getCurrentYearMonth();
    const maxMonth = txMonth > currentMonth ? txMonth : currentMonth;
    const { end } = getMonthRange(maxMonth);
    materializeRecurrencesForRange(db, input.date, end);

    const created = db
      .select()
      .from(transactions)
      .where(eq(transactions.recurrenceRuleId, rule.id))
      .all();

    return { created, recurrenceRule: rule };
  }

  const totalInstallments = input.totalInstallments ?? 1;
  if (totalInstallments > 1) {
    const groupId = crypto.randomUUID();
    const amounts =
      input.installmentMode === "per_installment"
        ? Array.from({ length: totalInstallments }, () => input.amountCents)
        : splitAmountIntoInstallments(input.amountCents, totalInstallments);

    const created = [];
    for (let i = 0; i < totalInstallments; i++) {
      const instDate = addMonths(input.date, i);
      const row = db
        .insert(transactions)
        .values({
          description: input.description,
          amountCents: amounts[i],
          type: input.type,
          date: instDate,
          categoryId: input.categoryId,
          recurrenceRuleId: null,
          installmentGroupId: groupId,
          installmentNumber: i + 1,
          totalInstallments,
          createdAt: nowIso,
        })
        .returning()
        .get();
      created.push(row);
    }
    return { created, recurrenceRule: null };
  }

  const row = db
    .insert(transactions)
    .values({
      description: input.description,
      amountCents: input.amountCents,
      type: input.type,
      date: input.date,
      categoryId: input.categoryId,
      recurrenceRuleId: null,
      installmentGroupId: null,
      installmentNumber: null,
      totalInstallments: null,
      createdAt: nowIso,
    })
    .returning()
    .get();

  return { created: [row], recurrenceRule: null };
}

export function updateTransaction(
  db: AppDatabase,
  id: number,
  input: {
    description?: string;
    amountCents?: number;
    type?: "income" | "expense";
    date?: string;
    categoryId?: number;
    scope?: "single" | "future";
  }
) {
  const existing = db.select().from(transactions).where(eq(transactions.id, id)).get();
  if (!existing) return null;

  if (input.categoryId) {
    const cat = db.select().from(categories).where(eq(categories.id, input.categoryId)).get();
    if (!cat) throw new Error("CATEGORY_NOT_FOUND");
  }

  const updateFields: Partial<typeof transactions.$inferInsert> = {};
  if (input.description !== undefined) updateFields.description = input.description;
  if (input.amountCents !== undefined) updateFields.amountCents = input.amountCents;
  if (input.type !== undefined) updateFields.type = input.type;
  if (input.categoryId !== undefined) updateFields.categoryId = input.categoryId;

  if (
    input.scope === "future" &&
    existing.installmentGroupId &&
    existing.installmentNumber !== null
  ) {
    const updated = db
      .update(transactions)
      .set(updateFields)
      .where(
        and(
          eq(transactions.installmentGroupId, existing.installmentGroupId),
          gte(transactions.installmentNumber, existing.installmentNumber)
        )
      )
      .returning()
      .all();
    return updated[0] ?? existing;
  }

  if (input.date !== undefined) updateFields.date = input.date;

  const updated = db
    .update(transactions)
    .set(updateFields)
    .where(eq(transactions.id, id))
    .returning()
    .get();

  return updated ?? null;
}

export function deleteTransaction(
  db: AppDatabase,
  id: number,
  scope: "single" | "future" = "single"
): boolean {
  const existing = db.select().from(transactions).where(eq(transactions.id, id)).get();
  if (!existing) return false;

  if (
    scope === "future" &&
    existing.installmentGroupId &&
    existing.installmentNumber !== null
  ) {
    db.delete(transactions)
      .where(
        and(
          eq(transactions.installmentGroupId, existing.installmentGroupId),
          gte(transactions.installmentNumber, existing.installmentNumber)
        )
      )
      .run();
    return true;
  }

  db.delete(transactions).where(eq(transactions.id, id)).run();
  return true;
}

