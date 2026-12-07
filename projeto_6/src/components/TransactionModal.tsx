"use client";

import { useEffect, useState } from "react";
import { X } from "lucide-react";
import type { CategoryDto, TransactionDto } from "@/lib/types";

interface TransactionModalProps {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
  categories: CategoryDto[];
  editing?: TransactionDto | null;
  defaultMonth: string;
}

export function TransactionModal({
  open,
  onClose,
  onSaved,
  categories,
  editing,
  defaultMonth,
}: TransactionModalProps) {
  const [type, setType] = useState<"expense" | "income">("expense");
  const [description, setDescription] = useState("");
  const [amountStr, setAmountStr] = useState("");
  const [date, setDate] = useState(`${defaultMonth}-01`);
  const [categoryId, setCategoryId] = useState<number>(0);
  const [mode, setMode] = useState<"single" | "installment" | "recurring">("single");
  const [totalInstallments, setTotalInstallments] = useState("2");
  const [installmentMode, setInstallmentMode] = useState<"total" | "per_installment">("total");
  const [frequency, setFrequency] = useState<"monthly" | "weekly" | "yearly">("monthly");
  const [endDate, setEndDate] = useState("");
  const [scope, setScope] = useState<"single" | "future">("single");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const filteredCategories = categories.filter((c) => c.type === type);

  useEffect(() => {
    if (!open) return;
    setError(null);
    if (editing) {
      setType(editing.type);
      setDescription(editing.description);
      setAmountStr((editing.amountCents / 100).toFixed(2).replace(".", ","));
      setDate(editing.date);
      setCategoryId(editing.categoryId);
      setMode("single");
      setScope("single");
    } else {
      const today = new Date().toISOString().slice(0, 10);
      const initialDate = today.startsWith(defaultMonth) ? today : `${defaultMonth}-01`;
      setType("expense");
      setDescription("");
      setAmountStr("");
      setDate(initialDate);
      const firstCat = categories.find((c) => c.type === "expense");
      setCategoryId(firstCat?.id ?? 0);
      setMode("single");
      setTotalInstallments("2");
      setInstallmentMode("total");
      setFrequency("monthly");
      setEndDate("");
    }
  }, [open, editing, defaultMonth, categories]);

  useEffect(() => {
    if (!open || editing) return;
    const valid = filteredCategories.some((c) => c.id === categoryId);
    if (!valid && filteredCategories.length > 0) {
      setCategoryId(filteredCategories[0].id);
    }
  }, [type, open, editing, categoryId, filteredCategories]);

  if (!open) return null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    const normalized = amountStr.trim().replace(/\./g, "").replace(",", ".");
    const numeric = Number(normalized);
    if (!Number.isFinite(numeric) || numeric <= 0) {
      setError("Informe um valor válido maior que zero.");
      return;
    }
    const amountCents = Math.round(numeric * 100);

    if (!categoryId) {
      setError("Selecione uma categoria.");
      return;
    }

    setSubmitting(true);
    try {
      if (editing) {
        const res = await fetch(`/api/transactions/${editing.id}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            description,
            amountCents,
            type,
            date,
            categoryId,
            scope: editing.installmentGroupId ? scope : "single",
          }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Erro ao atualizar transação");
      } else {
        const payload = {
          description,
          amountCents,
          type,
          date,
          categoryId,
          totalInstallments: mode === "installment" ? Number(totalInstallments) || 2 : 1,
          installmentMode: mode === "installment" ? installmentMode : "total",
          isRecurring: mode === "recurring",
          frequency: mode === "recurring" ? frequency : "monthly",
          endDate: mode === "recurring" && endDate ? endDate : null,
        };
        const res = await fetch("/api/transactions", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Erro ao criar transação");
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro inesperado");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200">
          <h2 className="text-lg font-semibold text-slate-900">
            {editing ? "Editar Transação" : "Nova Transação"}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">
              {error}
            </div>
          )}

          <div className="grid grid-cols-2 gap-2 p-1 bg-slate-100 rounded-xl">
            <button
              type="button"
              onClick={() => setType("expense")}
              className={`py-2 rounded-lg text-sm font-medium transition-colors ${
                type === "expense"
                  ? "bg-white text-rose-600 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Despesa
            </button>
            <button
              type="button"
              onClick={() => setType("income")}
              className={`py-2 rounded-lg text-sm font-medium transition-colors ${
                type === "income"
                  ? "bg-white text-emerald-600 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Receita
            </button>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Descrição</label>
            <input
              type="text"
              required
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Ex.: Supermercado, Salário, Aluguel..."
              className="w-full px-3.5 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-emerald-500 text-sm"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Valor (R$)</label>
              <input
                type="text"
                required
                value={amountStr}
                onChange={(e) => setAmountStr(e.target.value)}
                placeholder="0,00"
                className="w-full px-3.5 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-emerald-500 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Data</label>
              <input
                type="date"
                required
                value={date}
                onChange={(e) => setDate(e.target.value)}
                className="w-full px-3.5 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-emerald-500 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Categoria</label>
            <select
              value={categoryId}
              onChange={(e) => setCategoryId(Number(e.target.value))}
              className="w-full px-3.5 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-emerald-500 text-sm bg-white"
            >
              {filteredCategories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>

          {!editing && (
            <div className="space-y-3 pt-1">
              <label className="block text-sm font-medium text-slate-700">Repetição</label>
              <div className="grid grid-cols-3 gap-2">
                {[
                  { id: "single", label: "Única" },
                  { id: "installment", label: "Parcelada" },
                  { id: "recurring", label: "Recorrente" },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setMode(opt.id as "single" | "installment" | "recurring")}
                    className={`py-2 px-3 rounded-lg border text-xs font-medium transition-colors ${
                      mode === opt.id
                        ? "border-emerald-600 bg-emerald-50 text-emerald-700"
                        : "border-slate-200 text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>

              {mode === "installment" && (
                <div className="grid grid-cols-2 gap-3 p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">
                      Nº de parcelas
                    </label>
                    <input
                      type="number"
                      min={2}
                      max={120}
                      value={totalInstallments}
                      onChange={(e) => setTotalInstallments(e.target.value)}
                      className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-sm bg-white"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">
                      Valor informado é
                    </label>
                    <select
                      value={installmentMode}
                      onChange={(e) =>
                        setInstallmentMode(e.target.value as "total" | "per_installment")
                      }
                      className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-sm bg-white"
                    >
                      <option value="total">Valor total</option>
                      <option value="per_installment">Valor da parcela</option>
                    </select>
                  </div>
                </div>
              )}

              {mode === "recurring" && (
                <div className="grid grid-cols-2 gap-3 p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">
                      Frequência
                    </label>
                    <select
                      value={frequency}
                      onChange={(e) =>
                        setFrequency(e.target.value as "monthly" | "weekly" | "yearly")
                      }
                      className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-sm bg-white"
                    >
                      <option value="monthly">Mensal</option>
                      <option value="weekly">Semanal</option>
                      <option value="yearly">Anual</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">
                      Data fim (opcional)
                    </label>
                    <input
                      type="date"
                      value={endDate}
                      onChange={(e) => setEndDate(e.target.value)}
                      className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-sm bg-white"
                    />
                  </div>
                </div>
              )}
            </div>
          )}

          {editing && editing.installmentGroupId && (
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <label className="block text-xs font-medium text-slate-600 mb-1.5">
                Aplicar alteração em ({editing.installmentNumber}/{editing.totalInstallments})
              </label>
              <div className="flex gap-4 text-sm">
                <label className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="scope"
                    checked={scope === "single"}
                    onChange={() => setScope("single")}
                  />
                  Apenas esta parcela
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="scope"
                    checked={scope === "future"}
                    onChange={() => setScope("future")}
                  />
                  Esta e as futuras
                </label>
              </div>
            </div>
          )}

          <div className="flex justify-end gap-2 pt-3 border-t border-slate-200">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg border border-slate-300 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm font-medium hover:bg-emerald-700 disabled:opacity-60"
            >
              {submitting ? "Salvando..." : editing ? "Salvar alterações" : "Adicionar"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

