import { and, eq, gte, lte } from "drizzle-orm";
import type { AppDatabase } from "@/db";
import { categories, transactions } from "@/db/schema";
import {
  formatYearMonthLabel,
  getCurrentYearMonth,
  getLastNMonths,
  getMonthRange,
  getPreviousMonth,
  materializeRecurrencesForRange,
} from "@/lib/finance";
import { listTransactions } from "./transactions";

export function getDashboardData(
  db: AppDatabase,
  options: { month?: string | null; categoryId?: number | null }
) {
  const month = options.month || getCurrentYearMonth();
  const months = getLastNMonths(month, 6);
  const firstMonthRange = getMonthRange(months[0]);
  const currentMonthRange = getMonthRange(month);

  // Materialize recurrences across the 6-month window
  materializeRecurrencesForRange(db, firstMonthRange.start, currentMonthRange.end);

  const prevMonth = getPreviousMonth(month);
  const prevRange = getMonthRange(prevMonth);

  // Fetch all transactions in the 6-month window
  const windowConditions = [
    gte(transactions.date, firstMonthRange.start),
    lte(transactions.date, currentMonthRange.end),
  ];
  if (options.categoryId) {
    windowConditions.push(eq(transactions.categoryId, options.categoryId));
  }

  const windowTxs = db
    .select({
      id: transactions.id,
      amountCents: transactions.amountCents,
      type: transactions.type,
      date: transactions.date,
      categoryId: transactions.categoryId,
      categoryName: categories.name,
      categoryColor: categories.color,
      categoryIcon: categories.icon,
    })
    .from(transactions)
    .innerJoin(categories, eq(transactions.categoryId, categories.id))
    .where(and(...windowConditions))
    .all();

  let incomeCents = 0;
  let expenseCents = 0;
  let prevIncomeCents = 0;
  let prevExpenseCents = 0;

  const monthlyMap = new Map<string, { incomeCents: number; expenseCents: number }>();
  for (const m of months) {
    monthlyMap.set(m, { incomeCents: 0, expenseCents: 0 });
  }

  const categoryTotals = new Map<
    number,
    { categoryId: number; name: string; color: string; icon: string; totalCents: number }
  >();

  for (const tx of windowTxs) {
    const txMonth = tx.date.slice(0, 7);
    const bucket = monthlyMap.get(txMonth);
    if (bucket) {
      if (tx.type === "income") bucket.incomeCents += tx.amountCents;
      else bucket.expenseCents += tx.amountCents;
    }

    if (txMonth === month) {
      if (tx.type === "income") {
        incomeCents += tx.amountCents;
      } else {
        expenseCents += tx.amountCents;
        const prev = categoryTotals.get(tx.categoryId);
        if (prev) {
          prev.totalCents += tx.amountCents;
        } else {
          categoryTotals.set(tx.categoryId, {
            categoryId: tx.categoryId,
            name: tx.categoryName,
            color: tx.categoryColor,
            icon: tx.categoryIcon,
            totalCents: tx.amountCents,
          });
        }
      }
    } else if (txMonth === prevMonth) {
      if (tx.type === "income") prevIncomeCents += tx.amountCents;
      else prevExpenseCents += tx.amountCents;
    }
  }

  // If prevMonth wasn't in the 6-month window? (It is, since n=6). Still safe.
  void prevRange;

  const expensesByCategory = Array.from(categoryTotals.values())
    .sort((a, b) => b.totalCents - a.totalCents)
    .map((item) => ({
      ...item,
      percentage: expenseCents > 0 ? Math.round((item.totalCents / expenseCents) * 1000) / 10 : 0,
    }));

  const monthlyEvolution = months.map((m) => {
    const data = monthlyMap.get(m)!;
    return {
      month: m,
      label: formatYearMonthLabel(m),
      incomeCents: data.incomeCents,
      expenseCents: data.expenseCents,
      balanceCents: data.incomeCents - data.expenseCents,
    };
  });

  // Budget progress for all expense categories with a monthlyBudgetCents
  // Note: calculate spent from unfiltered month expenses for accuracy on budgets
  const allMonthExpenses = options.categoryId
    ? db
        .select({
          categoryId: transactions.categoryId,
          amountCents: transactions.amountCents,
        })
        .from(transactions)
        .where(
          and(
            eq(transactions.type, "expense"),
            gte(transactions.date, currentMonthRange.start),
            lte(transactions.date, currentMonthRange.end)
          )
        )
        .all()
    : windowTxs.filter((t) => t.date.slice(0, 7) === month && t.type === "expense");

  const spentByCat = new Map<number, number>();
  for (const e of allMonthExpenses) {
    spentByCat.set(e.categoryId, (spentByCat.get(e.categoryId) ?? 0) + e.amountCents);
  }

  const allCategories = db.select().from(categories).all();
  const budgetProgress = allCategories
    .filter((c) => c.type === "expense" && c.monthlyBudgetCents && c.monthlyBudgetCents > 0)
    .map((c) => {
      const budgetCents = c.monthlyBudgetCents!;
      const spentCents = spentByCat.get(c.id) ?? 0;
      const percentage = Math.round((spentCents / budgetCents) * 1000) / 10;
      const status: "ok" | "warning" | "exceeded" =
        percentage >= 100 ? "exceeded" : percentage >= 80 ? "warning" : "ok";
      return {
        categoryId: c.id,
        name: c.name,
        color: c.color,
        budgetCents,
        spentCents,
        percentage,
        status,
      };
    })
    .sort((a, b) => b.percentage - a.percentage);

  const monthTransactions = listTransactions(db, {
    month,
    categoryId: options.categoryId ?? null,
  });

  return {
    month,
    kpis: {
      incomeCents,
      expenseCents,
      balanceCents: incomeCents - expenseCents,
      prevIncomeCents,
      prevExpenseCents,
      prevBalanceCents: prevIncomeCents - prevExpenseCents,
    },
    expensesByCategory,
    monthlyEvolution,
    budgetProgress,
    transactions: monthTransactions,
  };
}

