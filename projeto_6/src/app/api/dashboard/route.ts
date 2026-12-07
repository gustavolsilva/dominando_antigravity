import { NextRequest, NextResponse } from "next/server";
import { getDb } from "@/db";
import { getDashboardData } from "@/lib/services/dashboard";

export async function GET(req: NextRequest) {
  try {
    const { searchParams } = new URL(req.url);
    const month = searchParams.get("month");
    const categoryIdParam = searchParams.get("categoryId");

    if (month && !/^\d{4}-\d{2}$/.test(month)) {
      return NextResponse.json({ error: "Formato de mês inválido (use YYYY-MM)" }, { status: 400 });
    }

    const db = getDb();
    const data = getDashboardData(db, {
      month,
      categoryId: categoryIdParam ? Number(categoryIdParam) : null,
    });

    return NextResponse.json(data);
  } catch (error) {
    console.error("GET /api/dashboard error:", error);
    return NextResponse.json({ error: "Erro ao carregar dashboard" }, { status: 500 });
  }
}

