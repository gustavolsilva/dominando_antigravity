# Design — Controle Financeiro Pessoal

## 1. Resumo do Entendimento
- **O que será construído:** Aplicação web de controle financeiro pessoal em **Next.js (Fullstack React)** com banco de dados **SQLite** local.
- **Objetivo:** Centralizar receitas e despesas, permitindo acompanhar a saúde financeira com cards KPI (saldo, receitas, despesas) e gráficos interativos de gastos.
- **Público-alvo:** Uso pessoal (usuário único, sem autenticação).
- **Funcionalidades do MVP:**
  - Cadastro de receitas e despesas com categorias personalizadas.
  - Filtros por período (mês/ano) e categoria no dashboard.
  - Metas/limites de orçamento por categoria.
  - Transações recorrentes e parceladas.
  - Importação e exportação via CSV/OFX.
- **Não-objetivos:** Multi-usuário/login, Open Finance e hospedagem em nuvem.

---

## 2. Suposições e Requisitos Não-Funcionais
- **Gráficos:** Além dos cards KPI (saldo, receitas e despesas), o dashboard inclui gráficos de gastos por categoria (rosca/pizza), evolução mensal (barras) e progresso de orçamento por categoria.
- **Desempenho e Escala:** Uso individual local com milhares de transações; consultas e agregações no SQLite respondendo abaixo de 200 ms.
- **Privacidade e Segurança:** Dados armazenados exclusivamente em arquivo SQLite local, sem exposição externa.
- **Confiabilidade e Manutenção:** Banco em arquivo único para backup simples e arquitetura enxuta em TypeScript.

---

## 3. Decision Log

| Decisão | Alternativas Consideradas | Motivo da Escolha |
| :--- | :--- | :--- |
| **Next.js (Fullstack React) + SQLite** | React (Vite) + Python/FastAPI (`uv`); React + Node.js/Express | Projeto único em TypeScript/React com menor sobrecarga operacional e API integrada via Route Handlers. |
| **Drizzle ORM + better-sqlite3** | Prisma; SQL puro | Leve, tipado, sem geração pesada de client e excelente performance síncrona para SQLite local. |
| **Valores em centavos (`INTEGER`)** | `REAL` / `FLOAT` | Evita erros de arredondamento em ponto flutuante nos cálculos financeiros. |
| **Datas em `YYYY-MM-DD` (`TEXT`)** | Timestamps UTC | Evita deslocamento de dia por fuso horário em lançamentos financeiros. |
| **Recharts para gráficos** | Chart.js; Victory | Integração idiomática com React, responsividade simples e boa interatividade. |
| **Recorrências materializadas sob demanda** | Geração infinita antecipada | Evita poluir o banco com registros futuros infinitos e simplifica alterações de regras. |

---

## 4. Design Final

### 4.1 Arquitetura
- **Frontend:** Next.js (App Router) + React + TypeScript + Tailwind CSS + Recharts.
- **Backend:** Next.js Route Handlers (`/api/*`) com validação via Zod.
- **Banco de Dados:** SQLite local via `better-sqlite3` e Drizzle ORM.

### 4.2 Modelo de Dados
- **`categories`**: `id`, `name`, `type` (`income` | `expense`), `color`, `icon`, `monthly_budget_cents` (opcional).
- **`transactions`**: `id`, `description`, `amount_cents`, `type` (`income` | `expense`), `date` (`YYYY-MM-DD`), `category_id`, `recurrence_rule_id` (opcional), `installment_group_id` (opcional), `installment_number`, `total_installments`, `created_at`.
- **`recurrence_rules`**: `id`, `description`, `amount_cents`, `type`, `category_id`, `frequency` (`monthly` | `weekly` | `yearly`), `start_date`, `end_date` (opcional), `active`.

### 4.3 Interface e Fluxo de Dados
- **`/` (Dashboard):**
  - Barra de filtros (mês/ano e categoria).
  - Cards KPI: Saldo do período, Total de Receitas, Total de Despesas (com comparativo do mês anterior).
  - Gráficos: Gastos por Categoria (rosca/pizza clicável para filtrar), Receitas vs. Despesas (barras dos últimos 6–12 meses) e Progresso de Orçamento por categoria (alertas em 80% e 100%).
  - Tabela de transações com busca, edição/exclusão e modal "+ Nova Transação".
- **`/categories`:** CRUD de categorias com cor, ícone e limite mensal.
- **Importação/Exportação (Modal ou `/import-export`):** Pré-visualização de CSV/OFX com detecção de duplicidades e mapeamento de categorias; exportação filtrada para CSV.
- **Endpoints:** `/api/dashboard`, `/api/transactions`, `/api/categories`, `/api/recurrences`, `/api/import`, `/api/export`.

### 4.4 Erros, Casos de Borda e Testes
- **Validação:** Schemas Zod nos Route Handlers (HTTP `400` para dados inválidos).
- **Importação:** Linhas inválidas ou duplicadas são destacadas na pré-visualização sem abortar o lote válido.
- **Parcelamentos:** Geração dos *N* lançamentos com possibilidade de editar/excluir parcela única ou futuras.
- **Exclusão de categoria:** Bloqueada se houver transações vinculadas (ou reatribuída para "Sem categoria").
- **Testes (Vitest):** Testes unitários para agregações, parcelamentos, recorrências e parsers CSV/OFX; testes de integração das rotas `/api/*` com SQLite em memória (`:memory:`).

