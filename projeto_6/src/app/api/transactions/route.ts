import { NextRequest, NextResponse } from "next/server";
import { getDb } from "@/db";
import { createTransaction, listTransactions } from "@/lib/services/transactions";
import { transactionCreateSchema } from "@/lib/validators";

export async function GET(req: NextRequest) {
  try {
    const { searchParams } = new URL(req.url);
    const month = searchParams.get("month");
    const categoryIdParam = searchParams.get("categoryId");
    const typeParam = searchParams.get("type");
    const search = searchParams.get("search");

    const db = getDb();
    const list = listTransactions(db, {
      month,
      categoryId: categoryIdParam ? Number(categoryIdParam) : null,
      type: typeParam === "income" || typeParam === "expense" ? typeParam : null,
      search,
    });

    return NextResponse.json({ transactions: list });
  } catch (error) {
    console.error("GET /api/transactions error:", error);
    return NextResponse.json({ error: "Erro ao listar transações" }, { status: 500 });
  }
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const parsed = transactionCreateSchema.safeParse(body);
    if (!parsed.success) {
      return NextResponse.json(
        { error: parsed.error.issues[0]?.message ?? "Dados inválidos" },
        { status: 400 }
      );
    }

    const db = getDb();
    const result = createTransaction(db, parsed.data);
    return NextResponse.json(result, { status: 201 });
  } catch (error) {
    if (error instanceof Error && error.message === "CATEGORY_NOT_FOUND") {
      return NextResponse.json({ error: "Categoria não encontrada" }, { status: 400 });
    }
    console.error("POST /api/transactions error:", error);
    return NextResponse.json({ error: "Erro ao criar transação" }, { status: 500 });
  }
}

