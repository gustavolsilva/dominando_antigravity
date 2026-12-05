import { and, eq, gte, lte } from "drizzle-orm";
import type { AppDatabase } from "@/db";
import { recurrenceRules, transactions } from "@/db/schema";

export function formatCurrencyBRL(cents: number): string {
  return new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
  }).format(cents / 100);
}

export function formatYearMonthLabel(yearMonth: string): string {
  const [year, month] = yearMonth.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, 1));
  return new Intl.DateTimeFormat("pt-BR", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(date);
}

export function getCurrentYearMonth(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  return `${y}-${m}`;
}

export function daysInMonth(year: number, month1Based: number): number {
  return new Date(Date.UTC(year, month1Based, 0)).getUTCDate();
}

export function addMonths(dateStr: string, months: number): string {
  const [y, m, d] = dateStr.split("-").map(Number);
  const totalMonths = y * 12 + (m - 1) + months;
  const targetYear = Math.floor(totalMonths / 12);
  const targetMonth = (totalMonths % 12) + 1;
  const maxDay = daysInMonth(targetYear, targetMonth);
  const targetDay = Math.min(d, maxDay);
  return `${String(targetYear).padStart(4, "0")}-${String(targetMonth).padStart(2, "0")}-${String(targetDay).padStart(2, "0")}`;
}

export function addDays(dateStr: string, days: number): string {
  const [y, m, d] = dateStr.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + days));
  const ty = dt.getUTCFullYear();
  const tm = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const td = String(dt.getUTCDate()).padStart(2, "0");
  return `${ty}-${tm}-${td}`;
}

export function addYears(dateStr: string, years: number): string {
  const [y, m, d] = dateStr.split("-").map(Number);
  const targetYear = y + years;
  const maxDay = daysInMonth(targetYear, m);
  const targetDay = Math.min(d, maxDay);
  return `${String(targetYear).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(targetDay).padStart(2, "0")}`;
}

export function getMonthRange(yearMonth: string): { start: string; end: string } {
  const [y, m] = yearMonth.split("-").map(Number);
  const lastDay = daysInMonth(y, m);
  return {
    start: `${yearMonth}-01`,
    end: `${yearMonth}-${String(lastDay).padStart(2, "0")}`,
  };
}

export function getPreviousMonth(yearMonth: string): string {
  const [y, m] = yearMonth.split("-").map(Number);
  const prevTotal = y * 12 + (m - 1) - 1;
  const py = Math.floor(prevTotal / 12);
  const pm = (prevTotal % 12) + 1;
  return `${String(py).padStart(4, "0")}-${String(pm).padStart(2, "0")}`;
}

export function getLastNMonths(yearMonth: string, n: number): string[] {
  const result: string[] = [];
  let current = yearMonth;
  for (let i = 0; i < n; i++) {
    result.unshift(current);
    current = getPreviousMonth(current);
  }
  return result;
}

export function splitAmountIntoInstallments(totalCents: number, count: number): number[] {
  if (count <= 1) return [totalCents];
  const base = Math.floor(totalCents / count);
  const remainder = totalCents - base * count;
  return Array.from({ length: count }, (_, idx) => (idx === 0 ? base + remainder : base));
}

export function getRecurrenceOccurrences(
  startDate: string,
  frequency: "monthly" | "weekly" | "yearly",
  rangeStart: string,
  rangeEnd: string,
  endDate?: string | null
): string[] {
  const effectiveEnd = endDate && endDate < rangeEnd ? endDate : rangeEnd;
  if (startDate > effectiveEnd) return [];

  const dates: string[] = [];
  let cursor = startDate;
  let step = 0;

  // Guard against runaway loops
  while (cursor <= effectiveEnd && step < 1200) {
    if (cursor >= rangeStart) {
      dates.push(cursor);
    }
    step += 1;
    if (frequency === "monthly") {
      cursor = addMonths(startDate, step);
    } else if (frequency === "weekly") {
      cursor = addDays(startDate, step * 7);
    } else {
      cursor = addYears(startDate, step);
    }
  }
  return dates;
}

export function materializeRecurrencesForRange(
  db: AppDatabase,
  rangeStart: string,
  rangeEnd: string
): number {
  const rules = db
    .select()
    .from(recurrenceRules)
    .where(eq(recurrenceRules.active, true))
    .all();

  let inserted = 0;
  const nowIso = new Date().toISOString();

  for (const rule of rules) {
    const occurrences = getRecurrenceOccurrences(
      rule.startDate,
      rule.frequency,
      rangeStart,
      rangeEnd,
      rule.endDate
    );

    if (occurrences.length === 0) continue;

    const existing = db
      .select({ date: transactions.date })
      .from(transactions)
      .where(
        and(
          eq(transactions.recurrenceRuleId, rule.id),
          gte(transactions.date, rangeStart),
          lte(transactions.date, rangeEnd)
        )
      )
      .all();

    const existingDates = new Set(existing.map((e) => e.date));

    for (const occDate of occurrences) {
      if (!existingDates.has(occDate)) {
        db.insert(transactions)
          .values({
            description: rule.description,
            amountCents: rule.amountCents,
            type: rule.type,
            date: occDate,
            categoryId: rule.categoryId,
            recurrenceRuleId: rule.id,
            installmentGroupId: null,
            installmentNumber: null,
            totalInstallments: null,
            createdAt: nowIso,
          })
          .run();
        inserted += 1;
      }
    }
  }

  return inserted;
}

