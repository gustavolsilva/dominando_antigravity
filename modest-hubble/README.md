# Radar IA Brasil

Site com temática **clean editorial** que agrega, pontua por relevância e exibe as notícias mais importantes sobre o **mercado de Inteligência Artificial** no Brasil, com **web scraping automático todos os dias a cada 6 horas** (00h, 06h, 12h e 18h BRT).

## Fontes Brasileiras Monitoradas

- **Canaltech** (Editoria de Inteligência Artificial + RSS)
- **Tecnoblog** (Tema Inteligência Artificial + RSS)
- **Olhar Digital** (Tag Inteligência Artificial + RSS)
- **TecMundo** (Feed filtrado pelo motor de relevância de IA)
- **NeoFeed** (Tag Inteligência Artificial — foco em negócios e mercado)
- **MIT Technology Review Brasil** (Cobertura executiva de IA)
- **IT Forum** (Mercado corporativo de tecnologia e IA)

## Instalação e Execução

### 1. Criar ambiente virtual e instalar dependências

Usando **uv** (recomendado):

```bash
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

Fallback via **python -m venv**:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Executar uma coleta inicial de notícias (CLI)

```bash
.venv/bin/python -m app.scraper
```

### 3. Iniciar o site e o agendador de 6 horas

```bash
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Acesse: `http://localhost:8000`

### 4. Executar os testes automatizados

```bash
.venv/bin/pytest -v
```

## Agendamento a cada 6 horas

- **Agendador integrado (`APScheduler`)**: roda automaticamente dentro do backend nos horários `00:00`, `06:00`, `12:00` e `18:00` (horário de Brasília).
- **Execução via CLI / Cron / `/schedule`**: basta acionar `.venv/bin/python -m app.scraper` (expressão cron `0 */6 * * *`).
