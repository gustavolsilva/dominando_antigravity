export interface ParsedImportRow {
  rowIndex: number;
  date: string;
  description: string;
  amountCents: number;
  type: "income" | "expense";
  categoryName?: string;
  valid: boolean;
  error?: string;
  duplicate?: boolean;
}

export function normalizeDate(raw: string): string | null {
  const trimmed = raw.trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(trimmed)) {
    return trimmed;
  }
  const brMatch = trimmed.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
  if (brMatch) {
    const [, dd, mm, yyyy] = brMatch;
    return `${yyyy}-${mm}-${dd}`;
  }
  const ofxMatch = trimmed.match(/^(\d{4})(\d{2})(\d{2})/);
  if (ofxMatch) {
    const [, yyyy, mm, dd] = ofxMatch;
    return `${yyyy}-${mm}-${dd}`;
  }
  return null;
}

export function parseLocalizedAmount(raw: string): number | null {
  let cleaned = raw.trim().replace(/[R$\s]/g, "");
  if (!cleaned) return null;

  // Handle Brazilian format: 1.234,56 or -150,50
  if (cleaned.includes(",")) {
    cleaned = cleaned.replace(/\./g, "").replace(",", ".");
  }
  const num = Number(cleaned);
  if (!Number.isFinite(num) || num === 0) return null;
  return Math.round(num * 100);
}

function splitCsvLine(line: string, delimiter: string): string[] {
  const result: string[] = [];
  let current = "";
  let inQuotes = false;

  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"';
        i++;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === delimiter && !inQuotes) {
      result.push(current.trim());
      current = "";
    } else {
      current += ch;
    }
  }
  result.push(current.trim());
  return result;
}

export function parseCsvContent(content: string): ParsedImportRow[] {
  const lines = content
    .replace(/^\uFEFF/, "")
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l.length > 0);

  if (lines.length < 2) return [];

  const headerLine = lines[0];
  const delimiter = headerLine.split(";").length > headerLine.split(",").length ? ";" : ",";
  const headers = splitCsvLine(headerLine, delimiter).map((h) => h.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""));

  const findCol = (candidates: string[]) =>
    headers.findIndex((h) => candidates.some((c) => h === c || h.includes(c)));

  const dateCol = findCol(["data", "date", "dt"]);
  const descCol = findCol(["descricao", "description", "historico", "memo", "titulo", "nome"]);
  const amountCol = findCol(["valor", "amount", "quantia", "total"]);
  const typeCol = findCol(["tipo", "type"]);
  const categoryCol = findCol(["categoria", "category"]);

  return lines.slice(1).map((line, idx) => {
    const cols = splitCsvLine(line, delimiter);
    const rawDate = dateCol >= 0 ? cols[dateCol] ?? "" : "";
    const rawDesc = descCol >= 0 ? cols[descCol] ?? "" : "";
    const rawAmount = amountCol >= 0 ? cols[amountCol] ?? "" : "";
    const rawType = typeCol >= 0 ? (cols[typeCol] ?? "").toLowerCase() : "";
    const rawCategory = categoryCol >= 0 ? cols[categoryCol] ?? "" : "";

    const date = normalizeDate(rawDate);
    const signedCents = parseLocalizedAmount(rawAmount);
    const description = rawDesc.trim();

    if (!date) {
      return {
        rowIndex: idx + 2,
        date: rawDate,
        description,
        amountCents: 0,
        type: "expense",
        categoryName: rawCategory || undefined,
        valid: false,
        error: "Data inválida",
      };
    }

    if (!description) {
      return {
        rowIndex: idx + 2,
        date,
        description: "",
        amountCents: 0,
        type: "expense",
        categoryName: rawCategory || undefined,
        valid: false,
        error: "Descrição vazia",
      };
    }

    if (signedCents === null) {
      return {
        rowIndex: idx + 2,
        date,
        description,
        amountCents: 0,
        type: "expense",
        categoryName: rawCategory || undefined,
        valid: false,
        error: "Valor inválido ou zero",
      };
    }

    let type: "income" | "expense" = signedCents < 0 ? "expense" : "income";
    if (rawType.includes("despesa") || rawType.includes("expense") || rawType === "d" || rawType === "debit") {
      type = "expense";
    } else if (rawType.includes("receita") || rawType.includes("income") || rawType === "c" || rawType === "credit") {
      type = "income";
    } else if (typeCol < 0 && signedCents > 0) {
      // If no explicit type column and amount is positive without minus, keep income; negative is expense
      type = "income";
    }

    return {
      rowIndex: idx + 2,
      date,
      description,
      amountCents: Math.abs(signedCents),
      type,
      categoryName: rawCategory || undefined,
      valid: true,
    };
  });
}

export function parseOfxContent(content: string): ParsedImportRow[] {
  const blocks = content.split(/<STMTTRN>/i).slice(1);
  return blocks.map((block, idx) => {
    const endIdx = block.search(/<\/STMTTRN>/i);
    const body = endIdx >= 0 ? block.slice(0, endIdx) : block;

    const getTag = (tag: string): string => {
      const regex = new RegExp(`<${tag}>([^<\\r\\n]+)`, "i");
      const match = body.match(regex);
      return match ? match[1].trim() : "";
    };

    const rawDate = getTag("DTPOSTED");
    const rawAmount = getTag("TRNAMT");
    const rawType = getTag("TRNTYPE").toUpperCase();
    const memo = getTag("MEMO") || getTag("NAME") || "Transação OFX";

    const date = normalizeDate(rawDate);
    const signedCents = parseLocalizedAmount(rawAmount);

    if (!date || signedCents === null) {
      return {
        rowIndex: idx + 1,
        date: rawDate,
        description: memo,
        amountCents: 0,
        type: "expense",
        valid: false,
        error: !date ? "Data OFX inválida" : "Valor OFX inválido",
      };
    }

    const type: "income" | "expense" =
      signedCents < 0 || rawType === "DEBIT" || rawType === "PAYMENT" ? "expense" : "income";

    return {
      rowIndex: idx + 1,
      date,
      description: memo,
      amountCents: Math.abs(signedCents),
      type,
      valid: true,
    };
  });
}

export function buildCsvExport(
  rows: Array<{
    date: string;
    description: string;
    type: "income" | "expense";
    categoryName: string;
    amountCents: number;
    installmentLabel?: string;
  }>
): string {
  const header = "Data;Descrição;Tipo;Categoria;Valor (BRL);Parcela";
  const escape = (v: string) => `"${v.replace(/"/g, '""')}"`;
  const lines = rows.map((r) => {
    const typeLabel = r.type === "income" ? "Receita" : "Despesa";
    const amountFormatted = (r.amountCents / 100).toFixed(2).replace(".", ",");
    return [
      r.date,
      escape(r.description),
      typeLabel,
      escape(r.categoryName),
      amountFormatted,
      r.installmentLabel ?? "",
    ].join(";");
  });
  return "\uFEFF" + [header, ...lines].join("\r\n");
}

