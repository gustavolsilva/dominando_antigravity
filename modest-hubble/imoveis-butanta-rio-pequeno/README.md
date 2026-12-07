# Casas Butantã & Rio Pequeno

Aplicação web completa para **venda e aluguel de casas** nos bairros das regiões do **Butantã** e do **Rio Pequeno** (Zona Oeste de São Paulo - SP).

## Funcionalidades

- **Vitrine de Casas**: filtros combináveis por finalidade (Venda / Aluguel), região (Butantã / Rio Pequeno), bairro, tipo de casa (Casa Térrea, Sobrado, Casa em Condomínio, Casa de Vila), faixa de preço, quartos, vagas, busca livre e ordenação.
- **Detalhes e Galeria de Fotos**: visualização completa com carrossel de fotos, miniaturas, área (m²), quartos, suítes, banheiros, vagas, IPTU, condomínio e comodidades.
- **Botão de Contato via WhatsApp**: link direto `https://wa.me/55...` com mensagem pré-preenchida contendo título, finalidade, bairro, região e valor do imóvel.
- **Painel do Anunciante**: cadastro e login de anunciantes com sessão via cookie `HttpOnly`, publicação de imóveis com upload de múltiplas fotos (JPG, PNG, WEBP), definição de foto de capa, edição, alteração de status (Disponível / Vendido / Alugado) e exclusão.
- **Dados de Demonstração**: 6 casas realistas no Butantã e Rio Pequeno + conta demo (`corretor@butantariopequeno.com.br` / `Demo@2026`).

## Como executar

### 1. Ambiente virtual (uv ou python -m venv)

```bash
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

Fallback:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Iniciar o servidor

```bash
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8001
```

Acesse: `http://localhost:8001`

### 3. Executar os testes

```bash
.venv/bin/pytest -v
```

### 4. Web Scraping de portais (a cada 2 horas)

- **Agendador automático integrado (`APScheduler`)**: roda automaticamente a cada **2 horas** (`00h, 02h, 04h, ..., 22h` — horário de Brasília) enquanto o servidor FastAPI estiver ativo.
- **Execução manual via CLI**:

```bash
.venv/bin/python -m app.scraper
```

- **Execução manual pela interface**: clique no botão **"↻ Atualizar ofertas agora"** na barra de monitoramento acima do catálogo.
- Caso algum portal externo aplique bloqueio anti-bot/Cloudflare, o coletor registra o status de forma transparente sem tentar burlar o desafio e continua nos demais portais acessíveis.
