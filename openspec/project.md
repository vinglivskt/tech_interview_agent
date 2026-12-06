# tech_interview_agent — проектный контекст

## Назначение

Локальный ассистент для подготовки к техническим собеседованиям. Пользователь тренируется в 4 режимах, получает оценку/разбор от LLM и видит накопленную статистику.

## Архитектура

- `backend/` — FastAPI (Python 3.12, uv). Точка входа: `backend/src/main.py`. Настройки: `backend/src/config.py` (pydantic-settings, `.env`).
- `frontend/` — React 18 + Vite + TypeScript (`frontend/src`).
- Сервисы: `api` (:8000), `frontend` (:3000), `qdrant` (:6333), `postgres` (:5433->5432). LLM/эмбеддинги — Ollama на хосте (`:11434`) по умолчанию.

## Модули backend

- `src/core/` — конфиг, логгер, deps (X-Username), интерфейсы LLM/embeddings/vectorstore, structured output, LangSmith.
- `src/db/` — SQLAlchemy async модели/репозитории/writer (статистика, пользователи, сессии, ответы, сценарии дизайна).
- `src/features/chat/` — RAG-чат/интервью, ingest docx, работа с docx (сохранение/правка вопросов).
- `src/features/quiz/` — квиз с 4 вариантами.
- `src/features/sobes/` — устное собеседование (классификация, подбор, скоринг).
- `src/features/design/` — системный дизайн (LangGraph-граф, сценарии, библиотека, RAG).
- `src/features/stats/` — агрегированная статистика.

## Данные и артефакты

- Источник вопросов RAG: `backend/src/interview_questions.docx`.
- Промпты: `backend/prompts/{chat,quiz,sobes,design}/`.
- Сценарии дизайна: `backend/prompts/design/scenarios.yaml` (детальные), `backend/prompts/design/library.yaml` (библиотека).

## Внешние зависимости/флаги

- `LLM_PROVIDER=ollama|opencode` (генерация); эмбеддинги всегда Ollama.
- `DESIGN_CHECKPOINTER=memory|postgres`.
- `LANGSMITH_TRACING` + `LANGSMITH_API_KEY` для трассировки.
- При недоступности Qdrant/Postgres API поднимается, но зависимые эндпоинты деградируют.
