import { describe, expect, it } from "vitest";
import { createTestDb } from "@/db";
import { categories } from "@/db/schema";
import {
  addMonths,
  getRecurrenceOccurrences,
  splitAmountIntoInstallments,
} from "@/lib/finance";
import {
  buildCsvExport,
  parseCsvContent,
  parseOfxContent,
} from "@/lib/import-export";
import { getDashboardData } from "@/lib/services/dashboard";
import {
  createTransaction,
  deleteTransaction,
  listTransactions,
  updateTransaction,
} from "@/lib/services/transactions";

describe("Finance date & installment helpers", () => {
  it("clamps end-of-month dates when adding months", () => {
    expect(addMonths("2026-01-31", 1)).toBe("2026-02-28");
    expect(addMonths("2024-01-31", 1)).toBe("2024-02-29");
    expect(addMonths("2026-11-15", 2)).toBe("2027-01-15");
  });

  it("splits installment amounts without losing cents", () => {
    expect(splitAmountIntoInstallments(10000, 3)).toEqual([3334, 3333, 3333]);
    expect(splitAmountIntoInstallments(9000, 3)).toEqual([3000, 3000, 3000]);
  });

  it("computes monthly recurrence occurrences within a range", () => {
    const occ = getRecurrenceOccurrences("2026-01-10", "monthly", "2026-02-01", "2026-04-30");
    expect(occ).toEqual(["2026-02-10", "2026-03-10", "2026-04-10"]);
  });
});

describe("CSV & OFX import/export", () => {
  it("parses Brazilian CSV with semicolons and flags invalid rows", () => {
    const csv = [
      "Data;Descrição;Valor;Tipo;Categoria",
      "15/11/2026;Mercado Central;-250,50;Despesa;Alimentação",
      "20/11/2026;Salário;5.000,00;Receita;Salário",
      "invalida;Sem data;100,00;Despesa;",
    ].join("\n");

    const rows = parseCsvContent(csv);
    expect(rows).toHaveLength(3);
    expect(rows[0]).toMatchObject({
      valid: true,
      date: "2026-11-15",
      description: "Mercado Central",
      amountCents: 25050,
      type: "expense",
    });
    expect(rows[1]).toMatchObject({
      valid: true,
      date: "2026-11-20",
      amountCents: 500000,
      type: "income",
    });
    expect(rows[2].valid).toBe(false);
  });

  it("parses OFX STMTTRN blocks", () => {
    const ofx = `
      <OFX>
        <BANKMSGSRSV1>
          <STMTTRN>
            <TRNTYPE>DEBIT
            <DTPOSTED>20261110120000
            <TRNAMT>-89.90
            <MEMO>Farmácia São Paulo
          </STMTTRN>
        </BANKMSGSRSV1>
      </OFX>
    `;
    const rows = parseOfxContent(ofx);
    expect(rows).toHaveLength(1);
    expect(rows[0]).toMatchObject({
      valid: true,
      date: "2026-11-10",
      description: "Farmácia São Paulo",
      amountCents: 8990,
      type: "expense",
    });
  });

  it("builds UTF-8 CSV export", () => {
    const csv = buildCsvExport([
      {
        date: "2026-11-10",
        description: "Almoço",
        type: "expense",
        categoryName: "Alimentação",
        amountCents: 4590,
      },
    ]);
    expect(csv).toContain("Data;Descrição;Tipo;Categoria;Valor (BRL);Parcela");
    expect(csv).toContain('2026-11-10;"Almoço";Despesa;"Alimentação";45,90;');
  });
});

describe("Transactions & Dashboard SQLite integration", () => {
  it("creates installments, updates/deletes future installments, and aggregates dashboard", () => {
    const { db, sqlite } = createTestDb();
    try {
      const allCats = db.select().from(categories).all();
      const foodCat = allCats.find((c) => c.name === "Alimentação")!;
      const salaryCat = allCats.find((c) => c.name === "Salário")!;

      // Income in 2026-11
      createTransaction(db, {
        description: "Salário Mensal",
        amountCents: 500000,
        type: "income",
        date: "2026-11-05",
        categoryId: salaryCat.id,
      });

      // 3 installments starting 2026-11
      const inst = createTransaction(db, {
        description: "Notebook",
        amountCents: 300000,
        type: "expense",
        date: "2026-11-10",
        categoryId: foodCat.id,
        totalInstallments: 3,
        installmentMode: "total",
      });
      expect(inst.created).toHaveLength(3);

      // Recurring expense starting 2026-10
      createTransaction(db, {
        description: "Internet Fibra",
        amountCents: 12000,
        type: "expense",
        date: "2026-10-15",
        categoryId: foodCat.id,
        isRecurring: true,
        frequency: "monthly",
      });

      const dashNov = getDashboardData(db, { month: "2026-11" });
      expect(dashNov.kpis.incomeCents).toBe(500000);
      // 100000 (1/3 Notebook) + 12000 (Internet Fibra materialized for Nov)
      expect(dashNov.kpis.expenseCents).toBe(112000);
      expect(dashNov.kpis.balanceCents).toBe(388000);
      expect(dashNov.expensesByCategory).toHaveLength(1);
      expect(dashNov.expensesByCategory[0].percentage).toBe(100);
      expect(dashNov.budgetProgress.find((b) => b.categoryId === foodCat.id)?.spentCents).toBe(112000);

      // Update future installments from 2/3
      const secondInst = inst.created[1];
      updateTransaction(db, secondInst.id, {
        description: "Notebook Atualizado",
        scope: "future",
      });

      const decList = listTransactions(db, { month: "2026-12" });
      expect(decList.some((t) => t.description === "Notebook Atualizado")).toBe(true);

      // Delete future installments from 2/3
      deleteTransaction(db, secondInst.id, "future");
      const janList = listTransactions(db, { month: "2027-01" });
      expect(janList.some((t) => t.description.includes("Notebook"))).toBe(false);
    } finally {
      sqlite.close();
    }
  });
});

