# Proposal: Test-suite health and coverage guardrails

## Why

После перехода LLM-слоя на LangChain structured output тесты остались на старом HTTP/JSON-контракте: 44 из 238 бэкенд-тестов падали, часть тестов обращалась к реальному OpenCode API, а отчёт покрытия показывал 70.6% backend и 9.2% frontend. Из-за этого `make test`/`make coverage` нельзя использовать как достоверный гейт, а непокрытые критичные модули (БД, загрузка RAG, docx, main) остаются без регрессионной защиты.

## What Changes

- Привести тест-даблы и юнит-тесты провайдеров к актуальному контракту `generate` / `generate_structured` (LangChain), без обращений к реальным Ollama/OpenCode/LangSmith.
- Зафиксировать единый контракт тестового набора: зелёный прогон без сети и секретов, детерминированность, отсутствие «спящих» падений из-за устаревших API.
- Ввести измеримый coverage-гейт: `make coverage` собирает единый отчёт и падает, если покрытие ниже согласованных порогов (backend и frontend раздельно).
- Приоритизировать и покрыть тестами непокрытые критичные участки backend (БД/репозитории, ingest/RAG, docx, запуск приложения) и frontend (хуки режимов, `App`, `AppShell`, `UserContext`, `StatsView`).
- Синхронизировать требование `llm-provider-routing` про retry без `reasoning_effort` с фактической реализацией OpenCode-клиента.

## Capabilities

### New Capabilities
- `quality-gates`: контракт автоматической проверки качества репозитория — что считается валидным тестовым прогоном, как тесты изолируются от внешних сервисов, как измеряется и гейтится покрытие, какие модули обязаны иметь регрессионные тесты.

### Modified Capabilities
<!-- Нет: поведение продукта не меняется; исправление клиента OpenCode возвращает его к уже зафиксированному требованию llm-provider-routing. -->

## Impact

- `tests/` (unit/integration): обновление даблов и тестов провайдеров, новые тесты на непокрытые модули.
- `backend/src/features/chat/providers/opencode.py`: единый путь LangChain + повтор запроса без `reasoning_effort` при отказе модели.
- `Makefile`, `pyproject.toml`, `frontend/vitest.config.ts`, `frontend/package.json`: пороги покрытия и запуск гейтов.
- `scripts/build_coverage_report.py`: единый отчёт по backend/frontend.
- CI/локальный workflow: `make lint`, `make typecheck`, `make test`, `make coverage`.
