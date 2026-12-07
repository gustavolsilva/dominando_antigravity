import { NextRequest, NextResponse } from "next/server";
import { count, eq } from "drizzle-orm";
import { getDb } from "@/db";
import { categories, recurrenceRules, transactions } from "@/db/schema";
import { categoryUpdateSchema } from "@/lib/validators";

export async function PATCH(
  req: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await context.params;
    const categoryId = Number(id);
    if (!Number.isInteger(categoryId) || categoryId <= 0) {
      return NextResponse.json({ error: "ID inválido" }, { status: 400 });
    }

    const body = await req.json();
    const parsed = categoryUpdateSchema.safeParse(body);
    if (!parsed.success) {
      return NextResponse.json(
        { error: parsed.error.issues[0]?.message ?? "Dados inválidos" },
        { status: 400 }
      );
    }

    const db = getDb();
    const updated = db
      .update(categories)
      .set(parsed.data)
      .where(eq(categories.id, categoryId))
      .returning()
      .get();

    if (!updated) {
      return NextResponse.json({ error: "Categoria não encontrada" }, { status: 404 });
    }

    return NextResponse.json({ category: updated });
  } catch (error) {
    console.error("PATCH /api/categories/[id] error:", error);
    return NextResponse.json({ error: "Erro ao atualizar categoria" }, { status: 500 });
  }
}

export async function DELETE(
  _req: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await context.params;
    const categoryId = Number(id);
    if (!Number.isInteger(categoryId) || categoryId <= 0) {
      return NextResponse.json({ error: "ID inválido" }, { status: 400 });
    }

    const db = getDb();
    const [{ txCount }] = db
      .select({ txCount: count() })
      .from(transactions)
      .where(eq(transactions.categoryId, categoryId))
      .all();

    const [{ recCount }] = db
      .select({ recCount: count() })
      .from(recurrenceRules)
      .where(eq(recurrenceRules.categoryId, categoryId))
      .all();

    if (txCount > 0 || recCount > 0) {
      return NextResponse.json(
        { error: "Não é possível excluir categoria com transações ou recorrências vinculadas." },
        { status: 409 }
      );
    }

    const deleted = db
      .delete(categories)
      .where(eq(categories.id, categoryId))
      .returning()
      .get();

    if (!deleted) {
      return NextResponse.json({ error: "Categoria não encontrada" }, { status: 404 });
    }

    return NextResponse.json({ deleted: true });
  } catch (error) {
    console.error("DELETE /api/categories/[id] error:", error);
    return NextResponse.json({ error: "Erro ao excluir categoria" }, { status: 500 });
  }
}

