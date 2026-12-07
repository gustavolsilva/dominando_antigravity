import { NextRequest, NextResponse } from "next/server";
import { asc } from "drizzle-orm";
import { getDb } from "@/db";
import { categories } from "@/db/schema";
import { categoryInputSchema } from "@/lib/validators";

export async function GET() {
  try {
    const db = getDb();
    const list = db
      .select()
      .from(categories)
      .orderBy(asc(categories.type), asc(categories.name))
      .all();
    return NextResponse.json({ categories: list });
  } catch (error) {
    console.error("GET /api/categories error:", error);
    return NextResponse.json({ error: "Erro ao listar categorias" }, { status: 500 });
  }
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const parsed = categoryInputSchema.safeParse(body);
    if (!parsed.success) {
      return NextResponse.json(
        { error: parsed.error.issues[0]?.message ?? "Dados inválidos" },
        { status: 400 }
      );
    }

    const db = getDb();
    const created = db
      .insert(categories)
      .values({
        name: parsed.data.name,
        type: parsed.data.type,
        color: parsed.data.color,
        icon: parsed.data.icon,
        monthlyBudgetCents: parsed.data.monthlyBudgetCents ?? null,
      })
      .returning()
      .get();

    return NextResponse.json({ category: created }, { status: 201 });
  } catch (error) {
    console.error("POST /api/categories error:", error);
    return NextResponse.json({ error: "Erro ao criar categoria" }, { status: 500 });
  }
}

