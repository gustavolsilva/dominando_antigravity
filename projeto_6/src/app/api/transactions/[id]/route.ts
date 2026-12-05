import { NextRequest, NextResponse } from "next/server";
import { getDb } from "@/db";
import { deleteTransaction, updateTransaction } from "@/lib/services/transactions";
import { transactionUpdateSchema } from "@/lib/validators";

export async function PATCH(
  req: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await context.params;
    const txId = Number(id);
    if (!Number.isInteger(txId) || txId <= 0) {
      return NextResponse.json({ error: "ID inválido" }, { status: 400 });
    }

    const body = await req.json();
    const parsed = transactionUpdateSchema.safeParse(body);
    if (!parsed.success) {
      return NextResponse.json(
        { error: parsed.error.issues[0]?.message ?? "Dados inválidos" },
        { status: 400 }
      );
    }

    const db = getDb();
    const updated = updateTransaction(db, txId, parsed.data);
    if (!updated) {
      return NextResponse.json({ error: "Transação não encontrada" }, { status: 404 });
    }

    return NextResponse.json({ transaction: updated });
  } catch (error) {
    if (error instanceof Error && error.message === "CATEGORY_NOT_FOUND") {
      return NextResponse.json({ error: "Categoria não encontrada" }, { status: 400 });
    }
    console.error("PATCH /api/transactions/[id] error:", error);
    return NextResponse.json({ error: "Erro ao atualizar transação" }, { status: 500 });
  }
}

export async function DELETE(
  req: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const { id } = await context.params;
    const txId = Number(id);
    if (!Number.isInteger(txId) || txId <= 0) {
      return NextResponse.json({ error: "ID inválido" }, { status: 400 });
    }

    const { searchParams } = new URL(req.url);
    const scope = searchParams.get("scope") === "future" ? "future" : "single";

    const db = getDb();
    const ok = deleteTransaction(db, txId, scope);
    if (!ok) {
      return NextResponse.json({ error: "Transação não encontrada" }, { status: 404 });
    }

    return NextResponse.json({ deleted: true });
  } catch (error) {
    console.error("DELETE /api/transactions/[id] error:", error);
    return NextResponse.json({ error: "Erro ao excluir transação" }, { status: 500 });
  }
}

