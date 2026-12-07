import { NextRequest, NextResponse } from "next/server";
import { getDb } from "@/db";
import { getCurrentYearMonth } from "@/lib/finance";
import { buildCsvExport } from "@/lib/import-export";
import { listTransactions } from "@/lib/services/transactions";

export async function GET(req: NextRequest) {
  try {
    const { searchParams } = new URL(req.url);
    const month = searchParams.get("month") || getCurrentYearMonth();
    const categoryIdParam = searchParams.get("categoryId");

    const db = getDb();
    const rows = listTransactions(db, {
      month,
      categoryId: categoryIdParam ? Number(categoryIdParam) : null,
    });

    const csv = buildCsvExport(
      rows.map((r) => ({
        date: r.date,
        description: r.description,
        type: r.type,
        categoryName: r.categoryName,
        amountCents: r.amountCents,
        installmentLabel:
          r.installmentNumber && r.totalInstallments
            ? `${r.installmentNumber}/${r.totalInstallments}`
            : "",
      }))
    );

    return new NextResponse(csv, {
      status: 200,
      headers: {
        "Content-Type": "text/csv; charset=utf-8",
        "Content-Disposition": `attachment; filename="financas-${month}.csv"`,
      },
    });
  } catch (error) {
    console.error("GET /api/export error:", error);
    return NextResponse.json({ error: "Erro ao exportar CSV" }, { status: 500 });
  }
}

