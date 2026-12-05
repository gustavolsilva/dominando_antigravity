export interface CategoryDto {
  id: number;
  name: string;
  type: "income" | "expense";
  color: string;
  icon: string;
  monthlyBudgetCents: number | null;
}

export interface TransactionDto {
  id: number;
  description: string;
  amountCents: number;
  type: "income" | "expense";
  date: string;
  categoryId: number;
  categoryName: string;
  categoryColor: string;
  categoryIcon: string;
  recurrenceRuleId: number | null;
  installmentGroupId: string | null;
  installmentNumber: number | null;
  totalInstallments: number | null;
}

export interface DashboardData {
  month: string;
  kpis: {
    incomeCents: number;
    expenseCents: number;
    balanceCents: number;
    prevIncomeCents: number;
    prevExpenseCents: number;
    prevBalanceCents: number;
  };
  expensesByCategory: Array<{
    categoryId: number;
    name: string;
    color: string;
    icon: string;
    totalCents: number;
    percentage: number;
  }>;
  monthlyEvolution: Array<{
    month: string;
    label: string;
    incomeCents: number;
    expenseCents: number;
    balanceCents: number;
  }>;
  budgetProgress: Array<{
    categoryId: number;
    name: string;
    color: string;
    budgetCents: number;
    spentCents: number;
    percentage: number;
    status: "ok" | "warning" | "exceeded";
  }>;
  transactions: TransactionDto[];
}

