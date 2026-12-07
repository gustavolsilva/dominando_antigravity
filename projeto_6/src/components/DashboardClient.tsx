"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowDownCircle,
  ArrowUpCircle,
  ChevronLeft,
  ChevronRight,
  Download,
  Pencil,
  Plus,
  Repeat,
  Search,
  Trash2,
  Upload,
  Wallet,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatCurrencyBRL, getCurrentYearMonth, getPreviousMonth } from "@/lib/finance";
import type { CategoryDto, DashboardData, TransactionDto } from "@/lib/types";
import { TransactionModal } from "./TransactionModal";
import { ImportModal } from "./ImportModal";

function getNextMonth(yearMonth: string): string {
  const [y, m] = yearMonth.split("-").map(Number);
  const nextTotal = y * 12 + (m - 1) + 1;
  const ny = Math.floor(nextTotal / 12);
  const nm = (nextTotal % 12) + 1;
  return `${String(ny).padStart(4, "0")}-${String(nm).padStart(2, "0")}`;
}

export function DashboardClient() {
  const [month, setMonth] = useState<string>(() => getCurrentYearMonth());
  const [selectedCategoryId, setSelectedCategoryId] = useState<number | null>(null);
  const [search, setSearch] = useState("");
  const [data, setData] = useState<DashboardData | null>(null);
  const [categories, setCategories] = useState<CategoryDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [txModalOpen, setTxModalOpen] = useState(false);
  const [editingTx, setEditingTx] = useState<TransactionDto | null>(null);
  const [importModalOpen, setImportModalOpen] = useState(false);

  const fetchAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ month });
      if (selectedCategoryId) params.set("categoryId", String(selectedCategoryId));

      const [dashRes, catRes] = await Promise.all([
        fetch(`/api/dashboard?${params.toString()}`),
        fetch("/api/categories"),
      ]);

      if (!dashRes.ok) throw new Error("Erro ao carregar dados do dashboard");
      if (!catRes.ok) throw new Error("Erro ao carregar categorias");

      const dashJson: DashboardData = await dashRes.json();
      const catJson: { categories: CategoryDto[] } = await catRes.json();
      setData(dashJson);
      setCategories(catJson.categories);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro inesperado");
    } finally {
      setLoading(false);
    }
  }, [month, selectedCategoryId]);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  const filteredTransactions = useMemo(() => {
    if (!data) return [];
    if (!search.trim()) return data.transactions;
    const q = search.trim().toLowerCase();
    return data.transactions.filter(
      (t) =>
        t.description.toLowerCase().includes(q) ||
        t.categoryName.toLowerCase().includes(q)
    );
  }, [data, search]);

  async function handleDelete(tx: TransactionDto) {
    let scope: "single" | "future" = "single";
    if (tx.installmentGroupId) {
      const deleteFuture = window.confirm(
        `Esta é a parcela ${tx.installmentNumber}/${tx.totalInstallments}. Clique em OK para excluir esta e as futuras, ou Cancelar para excluir apenas esta.`
      );
      scope = deleteFuture ? "future" : "single";
    } else if (!window.confirm(`Excluir "${tx.description}"?`)) {
      return;
    }

    const res = await fetch(`/api/transactions/${tx.id}?scope=${scope}`, {
      method: "DELETE",
    });
    if (res.ok) {
      fetchAll();
    }
  }

  function handleExportCsv() {
    const params = new URLSearchParams({ month });
    if (selectedCategoryId) params.set("categoryId", String(selectedCategoryId));
    window.location.href = `/api/export?${params.toString()}`;
  }

  const kpis = data?.kpis;
  const balanceDelta = kpis ? kpis.balanceCents - kpis.prevBalanceCents : 0;
  const incomeDelta = kpis ? kpis.incomeCents - kpis.prevIncomeCents : 0;
  const expenseDelta = kpis ? kpis.expenseCents - kpis.prevExpenseCents : 0;

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center rounded-xl border border-slate-300 bg-white overflow-hidden">
            <button
              type="button"
              onClick={() => setMonth(getPreviousMonth(month))}
              className="p-2 hover:bg-slate-100 text-slate-600"
              title="Mês anterior"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <input
              type="month"
              value={month}
              onChange={(e) => e.target.value && setMonth(e.target.value)}
              className="px-2 py-1.5 text-sm font-medium text-slate-800 focus:outline-none"
            />
            <button
              type="button"
              onClick={() => setMonth(getNextMonth(month))}
              className="p-2 hover:bg-slate-100 text-slate-600"
              title="Próximo mês"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>

          <select
            value={selectedCategoryId ?? ""}
            onChange={(e) =>
              setSelectedCategoryId(e.target.value ? Number(e.target.value) : null)
            }
            className="px-3 py-2 rounded-xl border border-slate-300 text-sm bg-white text-slate-700"
          >
            <option value="">Todas as categorias</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.type === "income" ? "Receita" : "Despesa"})
              </option>
            ))}
          </select>

          {selectedCategoryId && (
            <button
              type="button"
              onClick={() => setSelectedCategoryId(null)}
              className="text-xs text-emerald-700 hover:underline font-medium"
            >
              Limpar filtro
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setImportModalOpen(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-300 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <Upload className="w-4 h-4" />
            Importar
          </button>
          <button
            type="button"
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-300 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <Download className="w-4 h-4" />
            Exportar CSV
          </button>
          <button
            type="button"
            onClick={() => {
              setEditingTx(null);
              setTxModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-medium hover:bg-emerald-700 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            Nova Transação
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-sm mb-2">
            <span>Saldo do Período</span>
            <Wallet className="w-5 h-5 text-slate-400" />
          </div>
          <p
            className={`text-2xl font-bold ${
              (kpis?.balanceCents ?? 0) >= 0 ? "text-slate-900" : "text-rose-600"
            }`}
          >
            {loading && !data ? "..." : formatCurrencyBRL(kpis?.balanceCents ?? 0)}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            vs. mês anterior: {balanceDelta >= 0 ? "+" : ""}
            {formatCurrencyBRL(balanceDelta)}
          </p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-sm mb-2">
            <span>Total de Receitas</span>
            <ArrowUpCircle className="w-5 h-5 text-emerald-500" />
          </div>
          <p className="text-2xl font-bold text-emerald-600">
            {loading && !data ? "..." : formatCurrencyBRL(kpis?.incomeCents ?? 0)}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            vs. mês anterior: {incomeDelta >= 0 ? "+" : ""}
            {formatCurrencyBRL(incomeDelta)}
          </p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-sm mb-2">
            <span>Total de Despesas</span>
            <ArrowDownCircle className="w-5 h-5 text-rose-500" />
          </div>
          <p className="text-2xl font-bold text-rose-600">
            {loading && !data ? "..." : formatCurrencyBRL(kpis?.expenseCents ?? 0)}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            vs. mês anterior: {expenseDelta >= 0 ? "+" : ""}
            {formatCurrencyBRL(expenseDelta)}
          </p>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Expenses by Category Donut */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Gastos por Categoria</h2>
              <p className="text-xs text-slate-500">
                Clique em uma fatia ou item para filtrar o período
              </p>
            </div>
          </div>

          {!data || data.expensesByCategory.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400">
              Nenhuma despesa registrada neste período.
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={data.expensesByCategory}
                      dataKey="totalCents"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={55}
                      outerRadius={88}
                      paddingAngle={2}
                      onClick={(entry) => {
                        const catId = (entry as unknown as { payload?: { categoryId?: number } })
                          ?.payload?.categoryId;
                        if (catId) {
                          setSelectedCategoryId((prev) => (prev === catId ? null : catId));
                        }
                      }}
                      className="cursor-pointer outline-none"
                    >
                      {data.expensesByCategory.map((entry) => (
                        <Cell key={entry.categoryId} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip
                      formatter={(value) => formatCurrencyBRL(Number(value ?? 0))}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>

              <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                {data.expensesByCategory.map((item) => (
                  <button
                    key={item.categoryId}
                    type="button"
                    onClick={() =>
                      setSelectedCategoryId((prev) =>
                        prev === item.categoryId ? null : item.categoryId
                      )
                    }
                    className={`w-full flex items-center justify-between p-2 rounded-lg text-left text-xs transition-colors ${
                      selectedCategoryId === item.categoryId
                        ? "bg-slate-100 ring-1 ring-slate-300"
                        : "hover:bg-slate-50"
                    }`}
                  >
                    <span className="flex items-center gap-2 font-medium text-slate-700 truncate">
                      <span
                        className="w-3 h-3 rounded-full shrink-0"
                        style={{ backgroundColor: item.color }}
                      />
                      <span className="truncate">{item.name}</span>
                    </span>
                    <span className="text-slate-600 whitespace-nowrap ml-2">
                      {formatCurrencyBRL(item.totalCents)} ({item.percentage}%)
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Monthly Evolution Bar Chart */}
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <div className="mb-4">
            <h2 className="text-base font-semibold text-slate-900">
              Receitas vs. Despesas (Últimos 6 meses)
            </h2>
            <p className="text-xs text-slate-500">Comparativo mensal do fluxo financeiro</p>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={data?.monthlyEvolution ?? []}
                margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 12, fill: "#64748b" }} />
                <YAxis
                  tick={{ fontSize: 11, fill: "#64748b" }}
                  tickFormatter={(v) => `R$ ${Math.round(Number(v) / 100)}`}
                />
                <Tooltip
                  formatter={(value) => formatCurrencyBRL(Number(value ?? 0))}
                />
                <Legend />
                <Bar
                  dataKey="incomeCents"
                  name="Receitas"
                  fill="#10b981"
                  radius={[6, 6, 0, 0]}
                />
                <Bar
                  dataKey="expenseCents"
                  name="Despesas"
                  fill="#f43f5e"
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Budget Progress */}
      {data && data.budgetProgress.length > 0 && (
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900 mb-4">
            Progresso de Orçamento por Categoria
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.budgetProgress.map((b) => {
              const barWidth = Math.min(b.percentage, 100);
              const barColor =
                b.status === "exceeded"
                  ? "bg-rose-500"
                  : b.status === "warning"
                  ? "bg-amber-500"
                  : "bg-emerald-500";
              return (
                <div key={b.categoryId} className="space-y-1.5">
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium text-slate-800 flex items-center gap-2">
                      <span
                        className="w-2.5 h-2.5 rounded-full"
                        style={{ backgroundColor: b.color }}
                      />
                      {b.name}
                    </span>
                    <span className="text-xs text-slate-600">
                      {formatCurrencyBRL(b.spentCents)} / {formatCurrencyBRL(b.budgetCents)} (
                      <span
                        className={
                          b.status === "exceeded"
                            ? "text-rose-600 font-semibold"
                            : b.status === "warning"
                            ? "text-amber-600 font-semibold"
                            : "text-emerald-600 font-semibold"
                        }
                      >
                        {b.percentage}%
                      </span>
                      )
                    </span>
                  </div>
                  <div className="h-2.5 w-full rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all ${barColor}`}
                      style={{ width: `${barWidth}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Transactions Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Transações do Período</h2>
            <p className="text-xs text-slate-500">
              {filteredTransactions.length} lançamento(s) encontrado(s)
            </p>
          </div>
          <div className="relative w-full sm:w-72">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Buscar por descrição ou categoria..."
              className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
            />
          </div>
        </div>

        {filteredTransactions.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-400">
            Nenhuma transação encontrada para os filtros selecionados.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
                <tr>
                  <th className="px-5 py-3 text-left">Data</th>
                  <th className="px-5 py-3 text-left">Descrição</th>
                  <th className="px-5 py-3 text-left">Categoria</th>
                  <th className="px-5 py-3 text-right">Valor</th>
                  <th className="px-5 py-3 text-right">Ações</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredTransactions.map((tx) => (
                  <tr key={tx.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3 whitespace-nowrap font-mono text-xs text-slate-600">
                      {tx.date.split("-").reverse().join("/")}
                    </td>
                    <td className="px-5 py-3 font-medium text-slate-800">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span>{tx.description}</span>
                        {tx.installmentNumber && tx.totalInstallments && (
                          <span className="px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 text-[11px] font-medium">
                            {tx.installmentNumber}/{tx.totalInstallments}
                          </span>
                        )}
                        {tx.recurrenceRuleId && (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 text-[11px] font-medium">
                            <Repeat className="w-3 h-3" /> Recorrente
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-5 py-3 whitespace-nowrap">
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-700">
                        <span
                          className="w-2 h-2 rounded-full"
                          style={{ backgroundColor: tx.categoryColor }}
                        />
                        {tx.categoryName}
                      </span>
                    </td>
                    <td
                      className={`px-5 py-3 text-right font-semibold whitespace-nowrap ${
                        tx.type === "income" ? "text-emerald-600" : "text-rose-600"
                      }`}
                    >
                      {tx.type === "income" ? "+" : "-"} {formatCurrencyBRL(tx.amountCents)}
                    </td>
                    <td className="px-5 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingTx(tx);
                            setTxModalOpen(true);
                          }}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
                          title="Editar"
                        >
                          <Pencil className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(tx)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                          title="Excluir"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <TransactionModal
        open={txModalOpen}
        onClose={() => setTxModalOpen(false)}
        onSaved={fetchAll}
        categories={categories}
        editing={editingTx}
        defaultMonth={month}
      />

      <ImportModal
        open={importModalOpen}
        onClose={() => setImportModalOpen(false)}
        onImported={fetchAll}
        categories={categories}
      />
    </div>
  );
}
