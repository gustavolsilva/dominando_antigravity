import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import { getDb } from "@/db";
import { categories, transactions } from "@/db/schema";
import { parseCsvContent, parseOfxContent } from "@/lib/import-export";

const previewSchema = z.object({
  action: z.literal("preview"),
  format: z.enum(["csv", "ofx"]),
  content: z.string().min(1),
});

const commitSchema = z.object({
  action: z.literal("commit"),
  rows: z.array(
    z.object({
      date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
      description: z.string().trim().min(1).max(160),
      amountCents: z.number().int().positive(),
      type: z.enum(["income", "expense"]),
      categoryId: z.number().int().positive(),
    })
  ),
});

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const db = getDb();

    if (body?.action === "preview") {
      const parsed = previewSchema.safeParse(body);
      if (!parsed.success) {
        return NextResponse.json({ error: "Dados de pré-visualização inválidos" }, { status: 400 });
      }

      const rawRows =
        parsed.data.format === "csv"
          ? parseCsvContent(parsed.data.content)
          : parseOfxContent(parsed.data.content);

      const existing = db
        .select({
          date: transactions.date,
          amountCents: transactions.amountCents,
          description: transactions.description,
        })
        .from(transactions)
        .all();

      const existingKeys = new Set(
        existing.map(
          (e) => `${e.date}|${e.amountCents}|${e.description.trim().toLowerCase()}`
        )
      );

      const allCategories = db.select().from(categories).all();
      const defaultExpense = allCategories.find((c) => c.type === "expense")?.id ?? 1;
      const defaultIncome = allCategories.find((c) => c.type === "income")?.id ?? 1;

      const rows = rawRows.map((row) => {
        const key = `${row.date}|${row.amountCents}|${row.description.trim().toLowerCase()}`;
        const duplicate = row.valid && existingKeys.has(key);

        let suggestedCategoryId = row.type === "income" ? defaultIncome : defaultExpense;
        if (row.categoryName) {
          const match = allCategories.find(
            (c) =>
              c.name.toLowerCase() === row.categoryName!.toLowerCase() &&
              c.type === row.type
          );
          if (match) suggestedCategoryId = match.id;
        }

        return {
          ...row,
          duplicate,
          suggestedCategoryId,
        };
      });

      return NextResponse.json({ rows });
    }

    if (body?.action === "commit") {
      const parsed = commitSchema.safeParse(body);
      if (!parsed.success) {
        return NextResponse.json(
          { error: parsed.error.issues[0]?.message ?? "Dados inválidos para importação" },
          { status: 400 }
        );
      }

      const nowIso = new Date().toISOString();
      if (parsed.data.rows.length > 0) {
        db.insert(transactions)
          .values(
            parsed.data.rows.map((r) => ({
              description: r.description,
              amountCents: r.amountCents,
              type: r.type,
              date: r.date,
              categoryId: r.categoryId,
              recurrenceRuleId: null,
              installmentGroupId: null,
              installmentNumber: null,
              totalInstallments: null,
              createdAt: nowIso,
            }))
          )
          .run();
      }

      return NextResponse.json({ importedCount: parsed.data.rows.length }, { status: 201 });
    }

    return NextResponse.json({ error: "Ação inválida" }, { status: 400 });
  } catch (error) {
    console.error("POST /api/import error:", error);
    return NextResponse.json({ error: "Erro ao processar importação" }, { status: 500 });
  }
}

