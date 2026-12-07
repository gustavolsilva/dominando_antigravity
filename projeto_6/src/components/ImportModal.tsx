"use client";

import { useState } from "react";
import { AlertTriangle, CheckCircle2, Upload, X } from "lucide-react";
import { formatCurrencyBRL } from "@/lib/finance";
import type { CategoryDto } from "@/lib/types";

interface PreviewRow {
  rowIndex: number;
  date: string;
  description: string;
  amountCents: number;
  type: "income" | "expense";
  valid: boolean;
  error?: string;
  duplicate?: boolean;
  suggestedCategoryId: number;
  selected?: boolean;
  categoryId?: number;
}

interface ImportModalProps {
  open: boolean;
  onClose: () => void;
  onImported: () => void;
  categories: CategoryDto[];
}

export function ImportModal({ open, onClose, onImported, categories }: ImportModalProps) {
  const [rows, setRows] = useState<PreviewRow[]>([]);
  const [fileName, setFileName] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setFileName(file.name);
    setLoading(true);

    try {
      const content = await file.text();
      const format = file.name.toLowerCase().endsWith(".ofx") ? "ofx" : "csv";
      const res = await fetch("/api/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "preview", format, content }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Falha ao ler arquivo");

      const enriched: PreviewRow[] = (data.rows as PreviewRow[]).map((r) => ({
        ...r,
        selected: r.valid && !r.duplicate,
        categoryId: r.suggestedCategoryId,
      }));
      setRows(enriched);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao processar arquivo");
    } finally {
      setLoading(false);
    }
  }

  async function handleCommit() {
    const selectedRows = rows.filter((r) => r.valid && r.selected && r.categoryId);
    if (selectedRows.length === 0) {
      setError("Selecione ao menos uma linha válida para importar.");
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "commit",
          rows: selectedRows.map((r) => ({
            date: r.date,
            description: r.description,
            amountCents: r.amountCents,
            type: r.type,
            categoryId: r.categoryId!,
          })),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Erro ao importar transações");
      setRows([]);
      setFileName(null);
      onImported();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao salvar importação");
    } finally {
      setLoading(false);
    }
  }

  const validSelectedCount = rows.filter((r) => r.valid && r.selected).length;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-4xl max-h-[85vh] flex flex-col overflow-hidden">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Importar CSV ou OFX</h2>
            <p className="text-xs text-slate-500">
              Pré-visualize e ajuste categorias antes de gravar no banco.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-4 overflow-y-auto flex-1">
          {error && (
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">
              {error}
            </div>
          )}

          <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 rounded-xl p-6 cursor-pointer hover:border-emerald-500 hover:bg-emerald-50/30 transition-colors">
            <Upload className="w-8 h-8 text-slate-400 mb-2" />
            <span className="text-sm font-medium text-slate-700">
              {fileName ? `Arquivo: ${fileName}` : "Clique para selecionar um arquivo .csv ou .ofx"}
            </span>
            <span className="text-xs text-slate-500 mt-1">
              CSV esperado com colunas: Data, Descrição, Valor (e opcionalmente Tipo, Categoria)
            </span>
            <input
              type="file"
              accept=".csv,.ofx,.txt"
              onChange={handleFileChange}
              className="hidden"
            />
          </label>

          {rows.length > 0 && (
            <div className="border border-slate-200 rounded-xl overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
                  <tr>
                    <th className="p-3 text-left w-10">Inc.</th>
                    <th className="p-3 text-left">Data</th>
                    <th className="p-3 text-left">Descrição</th>
                    <th className="p-3 text-left">Categoria</th>
                    <th className="p-3 text-right">Valor</th>
                    <th className="p-3 text-left">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.map((row, idx) => (
                    <tr key={row.rowIndex} className={!row.valid ? "bg-rose-50/50" : ""}>
                      <td className="p-3">
                        <input
                          type="checkbox"
                          disabled={!row.valid}
                          checked={Boolean(row.selected)}
                          onChange={(e) => {
                            const next = [...rows];
                            next[idx] = { ...row, selected: e.target.checked };
                            setRows(next);
                          }}
                        />
                      </td>
                      <td className="p-3 whitespace-nowrap font-mono text-xs">{row.date}</td>
                      <td className="p-3">{row.description || "—"}</td>
                      <td className="p-3">
                        {row.valid ? (
                          <select
                            value={row.categoryId}
                            onChange={(e) => {
                              const next = [...rows];
                              next[idx] = { ...row, categoryId: Number(e.target.value) };
                              setRows(next);
                            }}
                            className="px-2 py-1 rounded border border-slate-300 text-xs bg-white"
                          >
                            {categories
                              .filter((c) => c.type === row.type)
                              .map((c) => (
                                <option key={c.id} value={c.id}>
                                  {c.name}
                                </option>
                              ))}
                          </select>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td
                        className={`p-3 text-right font-medium whitespace-nowrap ${
                          row.type === "income" ? "text-emerald-600" : "text-rose-600"
                        }`}
                      >
                        {row.valid ? formatCurrencyBRL(row.amountCents) : "—"}
                      </td>
                      <td className="p-3 text-xs whitespace-nowrap">
                        {!row.valid ? (
                          <span className="inline-flex items-center gap-1 text-rose-600">
                            <AlertTriangle className="w-3.5 h-3.5" /> {row.error}
                          </span>
                        ) : row.duplicate ? (
                          <span className="inline-flex items-center gap-1 text-amber-600">
                            <AlertTriangle className="w-3.5 h-3.5" /> Possível duplicata
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-emerald-600">
                            <CheckCircle2 className="w-3.5 h-3.5" /> Pronto
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="flex items-center justify-between px-6 py-4 border-t border-slate-200 bg-slate-50">
          <span className="text-xs text-slate-600">
            {validSelectedCount} transação(ões) selecionada(s)
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg border border-slate-300 text-sm font-medium text-slate-700 hover:bg-white"
            >
              Cancelar
            </button>
            <button
              type="button"
              disabled={loading || validSelectedCount === 0}
              onClick={handleCommit}
              className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm font-medium hover:bg-emerald-700 disabled:opacity-50"
            >
              {loading ? "Importando..." : "Confirmar Importação"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

