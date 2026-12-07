# Design & Especificação — App de Controle de Gastos Pessoais

## 1. Resumo do Entendimento (Understanding Summary)
- **O que será construído:** Um aplicativo web local em Python (Django) focado em **análise e categorização de gastos e receitas pessoais**.
- **Por que existe:** Facilitar o entendimento da vida financeira pessoal, combinando lançamentos manuais e importação de extratos/faturas em CSV com categorização automática e visualização clara.
- **Para quem é:** Uso individual, rodando localmente na máquina do usuário (`localhost`), sem necessidade de login.
- **Funcionalidades centrais:**
  - Cadastro manual de despesas e receitas.
  - Importação de extratos/faturas em CSV com pré-visualização, detecção de duplicatas e mapeamento de colunas.
  - Categorias personalizáveis e regras simples de auto-categorização por palavra-chave na descrição.
  - Painel analítico (Dashboard) com totais de receitas, despesas e saldo, evolução mensal e gráfico de despesas por categoria adaptativo.
- **Restrições técnicas:** Backend em Python com Django, ambiente virtual gerenciado via `uv` (ou `python -m venv` como fallback) e `.gitignore` protegendo arquivos locais/sensíveis.
- **Não-objetivos explícitos (fora do escopo da v1):** Autenticação/múltiplos usuários, integração automática com APIs bancárias (Open Finance), aplicativo mobile nativo e emissão de relatórios fiscais.

## 2. Suposições e Requisitos Não-Funcionais
- **Desempenho:** Carregamento de painéis, filtros e gráficos em < 500 ms para uso pessoal.
- **Escala:** 1 usuário local, suportando milhares a dezenas de milhares de lançamentos em SQLite.
- **Segurança e Privacidade:** Execução exclusivamente local sem autenticação na v1; banco SQLite (`db.sqlite3`), logs e variáveis de ambiente ignorados no `.gitignore`.
- **Confiabilidade:** Importação de CSV com validação de formato, suporte a UTF-8/Latin-1, suporte a formatos numéricos BR/US e prevenção de duplicatas por hash.
- **Manutenibilidade:** Estrutura Django limpa e modular, separando regras de negócio (`categorizer.py`, `csv_importer.py`) das views.

## 3. Log de Decisões (Decision Log)
| # | Decisão | Alternativas Consideradas | Motivo da Escolha |
|---|---------|---------------------------|-------------------|
| 1 | Uso individual local sem autenticação | Login multiusuário | Simplicidade e agilidade para uso pessoal local |
| 2 | Entrada via lançamento manual + importação CSV | Apenas manual; apenas CSV | Permite conciliar extratos/faturas e gastos avulsos |
| 3 | Incluir receitas além de despesas | Apenas despesas | Permite visualizar saldo mensal e fluxo de caixa |
| 4 | Django + Templates + Chart.js + SQLite | Flask + Jinja2; API REST + SPA | Preferência do solicitante; oferece ORM, migrations e Admin prontos |
| 5 | Gráfico adaptativo por categoria (Rosca até 4 categorias; Barras horizontais do maior para o menor acima de 4) | Gráfico de pizza/rosca fixo | Evita poluição visual quando há muitas categorias, facilitando leitura e ranking |

## 4. Design Final

### 4.1. Arquitetura e Componentes
- Projeto Django (`config/`) com app principal (`finance/`).
- **Models (`finance/models.py`):**
  - `Category`: `name`, `kind` (`expense` | `income`), `color`.
  - `CategorizationRule`: `keyword`, `category` (FK), `priority`.
  - `Transaction`: `date`, `description`, `amount` (`DecimalField`), `kind` (`expense` | `income`), `category` (FK `SET_NULL`, nullable), `source` (`manual` | `csv`), `dedup_hash` (unique/indexed para evitar duplicação na importação), `created_at`.
- **Serviços (`finance/services/`):**
  - `categorizer.py`: aplica regras por palavra-chave (case-insensitive) ordenadas por prioridade.
  - `csv_importer.py`: leitura de CSV (UTF-8 / Latin-1, separador `,` ou `;`), parsing de datas (`DD/MM/AAAA`, `AAAA-MM-DD`) e valores (BR/US), geração de `dedup_hash` e sugestão automática de categoria.

### 4.2. Telas
1. **Dashboard Analítico (`/`)**: Filtro de período, cards de Receitas/Despesas/Saldo, alerta de lançamentos sem categoria, gráfico adaptativo de Despesas por Categoria (Rosca se <= 4 categorias; Barras Horizontais ordenadas do maior para o menor se > 4) e gráfico de Evolução Mensal.
2. **Lançamentos (`/transactions/`)**: Filtros por período, tipo, categoria e busca textual; tabela com troca rápida de categoria, edição, exclusão e modal/formulário de novo lançamento manual.
3. **Importação de CSV (`/import/`)**: Upload + mapeamento de colunas (etapa 1) e pré-visualização com categoria sugerida + destaque de duplicatas antes de confirmar (etapa 2).
4. **Categorias e Regras (`/categories/`)**: CRUD de categorias e regras de auto-categorização + ação para reaplicar regras aos lançamentos sem categoria.

### 4.3. Estratégia de Testes
- Testes automatizados com `Django TestCase` cobrindo:
  - `categorizer.py` (prioridade e correspondência case-insensitive).
  - `csv_importer.py` (parsing BR/US, encoding, detecção de duplicatas).
  - Views principais (Dashboard com <= 4 e > 4 categorias, criação manual de lançamento e confirmação de importação CSV).

