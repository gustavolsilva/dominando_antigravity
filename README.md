# Dominando Antigravity

Repositório de estudos, experimentos e aplicações completas desenvolvidas com o **Google Antigravity**, explorando diferentes stacks (Python/FastAPI, Django, Flask, Next.js, React/Vite + TypeScript + Supabase), bancos locais (SQLite), Web Scraping agendado, testes automatizados e boas práticas de engenharia com agentes.

---

## Regras do Workspace (`GEMINI.md`)

O arquivo `GEMINI.md` na raiz define os padrões adotados nos projetos Python deste repositório:
- Criação de ambientes virtuais preferencialmente via **`uv`** (com fallback para `python -m venv`).
- Planejamento prévio (*implementation plan*) validado antes de iniciar o desenvolvimento.
- Uso de `.gitignore` estruturado para ignorar ambientes virtuais, binários, bancos locais, logs e credenciais.

---

## Projetos e Diretórios

| Diretório | Aplicação | Stack Principal | Destaques |
| :--- | :--- | :--- | :--- |
| **`modest-hubble/imoveis-butanta-rio-pequeno/`** | **Imóveis Butantã & Rio Pequeno** | Python, FastAPI, SQLite, APScheduler, BeautifulSoup4, HTML/CSS/JS | Portal de compra e aluguel de **casas e apartamentos** na Zona Oeste de SP com cadastro de imóveis e upload de múltiplas fotos por anunciantes, botão de **WhatsApp** com mensagem pré-preenchida, **composição de custos** (Condomínio + IPTU + Total mensal estimado) e **Web Scraping automático a cada 2 horas** em grandes portais e imobiliárias locais. |
| **`modest-hubble/`** | **Radar IA Brasil** | Python, FastAPI, SQLite, APScheduler, BeautifulSoup4, Feedparser | Site editorial clean que agrega, pontua por relevância e exibe notícias sobre o mercado de Inteligência Artificial no Brasil com **web scraping automático a cada 6 horas** (Canaltech, Tecnoblog, Olhar Digital, TecMundo, NeoFeed, MIT Tech Review BR e IT Forum). |
| **`projeto_2/`** | **Aura Sparkling Water** | Python nativo (`http.server`), SQLite, HTML/CSS/JS | Landing page de pré-venda de água com gás saborizada com zero dependências externas, efeito de bolhas em Canvas, reserva VIP, painel administrativo (`/admin`), exportação CSV e testes automatizados. |
| **`projeto_2_errt/`** | **Lumina Prime Imóveis** | HTML5, CSS3, JavaScript | Catálogo estático de imóveis de alto padrão em São Paulo (Itaim Bibi, Jardins, Vila Nova Conceição e Alphaville) com favoritos e contato via WhatsApp. |
| **`projeto_3/`** | **CYBERDEFENSE.LIVE (Masterclass)** | Python (`server.py`), HTML/CSS/JS | Landing page temática dark/cyber para divulgação de live de Cyber Security com partículas de rede em Canvas e layout responsivo. |
| **`projeto_4/`** | **Live Cyber Security — Sistema de Inscrições** | Python, Flask, SQLite, HTML/CSS/JS | Evolução da landing page de Cyber Security com backend Flask, contagem regressiva em tempo real, inscrição via AJAX, geração de `.ics` / Google Agenda e painel do organizador (`/dashboard`). |
| **`projeto_5/`** | **Gestão Financeira Pessoal (Django)** | Python, Django 6, SQLite | Aplicação de controle financeiro com categorias de despesas/receitas, importação CSV e regras de auto-categorização por palavras-chave. |
| **`projeto_6/`** | **Finanças Pessoais — Dashboard** | Next.js 16, React 19, TypeScript, Drizzle ORM, Better-SQLite3, Recharts, Tailwind CSS, Vitest | Dashboard moderno de controle financeiro pessoal com gráficos interativos, orçamentos, validação com Zod, persistência em SQLite local e testes com Vitest. |
| **`projeto_8/`** | **eBook: Arquitetura de Software na Era do Vibe Code** | React 19, Vite 6, TypeScript, Tailwind CSS 4, shadcn/ui, Radix UI, Supabase | Página de pré-lançamento de eBook com tema *dark tech*, componentes `shadcn/ui`, formulário VIP e integração com Supabase (`ebook_leads` + RLS). |

---

## Como Navegar e Executar

Cada subdiretório é autocontido e possui suas próprias dependências e instruções de execução (consulte o `README.md`, `requirements.txt` ou `package.json` dentro de cada projeto).

### Exemplo rápido — Imóveis Butantã & Rio Pequeno

```bash
cd modest-hubble/imoveis-butanta-rio-pequeno
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8001
```

### Exemplo rápido — Projetos Node.js (`projeto_6` / `projeto_8`)

```bash
cd projeto_6   # ou projeto_8
npm install
npm run dev
```

---

## Estrutura Geral

```text
dominando_antigravity/
├── GEMINI.md                          # Regras globais de desenvolvimento do workspace
├── README.md                          # Documentação geral do repositório
├── modest-hubble/                     # Radar IA Brasil + subprojeto Imóveis Butantã & Rio Pequeno
│   └── imoveis-butanta-rio-pequeno/   # Portal imobiliário com cadastro, WhatsApp e scraping 2h
├── projeto_2/                         # Aura Sparkling Water (Python nativo + SQLite)
├── projeto_2_errt/                    # Lumina Prime Imóveis (HTML/CSS/JS)
├── projeto_3/                         # CyberDefense.Live (estático + servidor Python)
├── projeto_4/                         # Live Cyber Security (Flask + SQLite + dashboard)
├── projeto_5/                         # Finanças Pessoais (Django + SQLite)
├── projeto_6/                         # Finanças Pessoais Dashboard (Next.js + Drizzle + SQLite)
└── projeto_8/                         # Pré-lançamento eBook Vibe Code (React + Vite + Supabase)
```
