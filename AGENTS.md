# AGENTS.md

Инструкции для AI-агентов, работающих с этим репозиторием.

## Источник истины по продукту

- Спецификации продукта: `openspec/specs/` (текущие возможности и контракты).
- Изменения/дельты: `openspec/changes/` (предлагаемые/архивированные изменения).
- Конфигурация OpenSpec: `openspec/config.yaml`.

Перед изменением поведения продукта:
1. Прочитай релевантную спецификацию в `openspec/specs/<capability>/spec.md`.
2. Если меняется контракт/поведение — оформляй change (proposal/spec delta/tasks) в `openspec/changes/`.
3. После реализации синхронизируй main-спеки с фактическим поведением.

`plans/PLAN_*.md` — исторические плановые документы; для текущего поведения опирайся на `openspec/specs/`.

## Проект

`tech_interview_agent` — локальный помощник для подготовки к техническим интервью.
Стек: Python 3.12/FastAPI + Qdrant (RAG) + Ollama + PostgreSQL (backend), React 18/Vite/TypeScript (frontend).
Режимы: `chat` (интервью/RAG), `quiz`, `sobes`, `design` (LangGraph). См. `openspec/specs/`.

## Команды

```bash
make dev-backend          # backend :8000
make dev-frontend         # frontend :3000
docker compose up --build # полный стек
make lint                 # ruff
make typecheck            # mypy
make test                 # pytest
```

## Правила изменений

- Сохраняй совместимость API-контрактов `/api/*`, если change явно не требует иного.
- Не коммить секреты (`.env`, ключи). Настройки — через env/`.env.example`.
- Промпты LLM лежат в `backend/prompts/`; изменения промптов проверяй ручным прогоном/скриптом.
- Для design-графа состояние сессии живёт в LangGraph checkpointer (thread_id = session_id).
- Эмбеддинги — всегда Ollama; генерация может переключаться Ollama/OpenCode Zen (см. `llm-provider-routing` spec).
