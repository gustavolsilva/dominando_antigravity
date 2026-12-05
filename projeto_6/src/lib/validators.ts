import { z } from "zod";

export const categoryInputSchema = z.object({
  name: z.string().trim().min(1, "Nome é obrigatório").max(60),
  type: z.enum(["income", "expense"]),
  color: z.string().regex(/^#[0-9a-fA-F]{6}$/, "Cor inválida"),
  icon: z.string().trim().min(1).max(40).default("Tag"),
  monthlyBudgetCents: z.number().int().positive().nullable().optional(),
});

export const categoryUpdateSchema = categoryInputSchema.partial();

export const transactionCreateSchema = z.object({
  description: z.string().trim().min(1, "Descrição é obrigatória").max(160),
  amountCents: z.number().int().positive("Valor deve ser maior que zero"),
  type: z.enum(["income", "expense"]),
  date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Data deve estar no formato YYYY-MM-DD"),
  categoryId: z.number().int().positive("Categoria é obrigatória"),
  totalInstallments: z.number().int().min(1).max(120).optional().default(1),
  installmentMode: z.enum(["total", "per_installment"]).optional().default("total"),
  isRecurring: z.boolean().optional().default(false),
  frequency: z.enum(["monthly", "weekly", "yearly"]).optional().default("monthly"),
  endDate: z
    .string()
    .regex(/^\d{4}-\d{2}-\d{2}$/)
    .nullable()
    .optional(),
});

export const transactionUpdateSchema = z.object({
  description: z.string().trim().min(1).max(160).optional(),
  amountCents: z.number().int().positive().optional(),
  type: z.enum(["income", "expense"]).optional(),
  date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
  categoryId: z.number().int().positive().optional(),
  scope: z.enum(["single", "future"]).optional().default("single"),
});

