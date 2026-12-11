# eBook: Arquitetura de Software na Era do Vibe Code

Página de pré-lançamento e cadastro em lista VIP para o eBook digital **"Arquitetura de Software na Era do Vibe Code"**, construída com **Vite + React + TypeScript**, **Tailwind CSS v4**, componentes **shadcn/ui** (`new-york`) e persistência de leads no **Supabase**.

---

## Funcionalidades

- **Apresentação do eBook**: seção hero em tema *dark tech* com capa 3D estilizada (`EbookCover`), pilares do conteúdo e selos de entrega (`PDF & EPUB inclusos`, `Acesso a templates`).
- **Formulário de Cadastro VIP (`RegistrationForm`)**:
  - Campos para **nome completo**, **e-mail profissional**, **momento atual na carreira** (`junior`, `pleno`, `senior`, `lideranca`) e **aceite de termos**.
  - Validação no cliente, estado de carregamento, tratamento de e-mail já cadastrado (`23505`) e tela de confirmação pós-envio.
- **Integração com Supabase**:
  - Gravação direta na tabela `public.ebook_leads` via `@supabase/supabase-js`.
  - **Row Level Security (RLS)** habilitado com política de `INSERT` público (`anon` e `authenticated`) condicionado a `accepted_terms = true`, sem `SELECT` público para proteger os e-mails cadastrados.

---

## Stack Principal

- **React 19** + **TypeScript** + **Vite 6**
- **Tailwind CSS 4** + `tw-animate-css`
- **shadcn/ui** (`radix-ui`, `class-variance-authority`, `clsx`, `tailwind-merge`, `lucide-react`)
- **Supabase** (`@supabase/supabase-js`)

---

## Estrutura do Projeto

```text
projeto_8/
├── .env.example                    # Modelo das variáveis de ambiente do Supabase
├── .gitignore                      # Ignora node_modules, dist, logs e .env*
├── components.json                 # Configuração do shadcn/ui (estilo new-york)
├── index.html                      # HTML raiz com tema dark ativado
├── package.json                    # Dependências e scripts (dev, build, preview)
├── tsconfig.json / tsconfig.app.json
├── vite.config.ts                  # Configuração Vite + Tailwind + alias @/
└── src/
    ├── App.tsx                     # Layout principal da página de lançamento
    ├── index.css                   # Tokens de tema e estilos base Tailwind
    ├── main.tsx                    # Ponto de entrada React
    ├── vite-env.d.ts               # Tipagem das variáveis VITE_SUPABASE_*
    ├── lib/
    │   ├── supabase.ts             # Cliente Supabase inicializado via env
    │   └── utils.ts                # Utilitário cn()
    └── components/
        ├── ebook-cover.tsx         # Mockup 3D da capa do eBook
        ├── registration-form.tsx   # Card "Entre para a Lista VIP" + integração Supabase
        └── ui/                     # Componentes shadcn/ui (badge, button, card, checkbox, input, label, separator)
```

---

## Configuração do Supabase

### 1. Tabela `public.ebook_leads`

A tabela utilizada pelo formulário possui as seguintes colunas:

- `id`: `uuid` (chave primária com `gen_random_uuid()`)
- `name`: `text not null`
- `email`: `text not null unique`
- `experience_level`: `text not null`
- `accepted_terms`: `boolean not null default false`
- `created_at`: `timestamptz not null default now()`

### 2. Variáveis de Ambiente

Copie `.env.example` para `.env.local` e preencha com os dados do seu projeto no Supabase (o arquivo `.env.local` é ignorado pelo `.gitignore`):

```env
VITE_SUPABASE_URL=https://seu-projeto.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_sua_chave_aqui
```

---

## Como Executar

```bash
cd projeto_8
npm install
npm run dev
```

Para gerar o build de produção:

```bash
npm run build
npm run preview
```
