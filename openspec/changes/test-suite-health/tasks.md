# Tasks

## 1. Стабилизировать тесты LLM-контракта

- [x] 1.1 Переписать `tests/unit/test_langchain.py` под актуальный контракт (`to_scoring_tuple`, `ClassificationBatch(items=...)`, отсутствие `use_structured` и `format="json"`); проверить `uv run pytest tests/unit/test_langchain.py -q`.
- [x] 1.2 Переписать `tests/unit/test_opencode_provider.py` на мок `_get_model`/`ChatOpenAI`, убрать проверки удалённого HTTP-пути; проверить `uv run pytest tests/unit/test_opencode_provider.py -q`.
- [x] 1.3 Обновить двойники `DummyLLM`/`_RecorderLLM` в `tests/unit/design/test_design_service_graph.py`, `tests/unit/test_langsmith_gate.py`, `tests/integration/test_design_api.py`, `tests/integration/test_sobes_extended_api.py` на `generate_structured` с Pydantic-моделями; проверить прогон этих файлов.
- [x] 1.4 Вернуть в `OpenCodeClient` повтор запроса без `reasoning_effort` при отказе модели; проверить `tests/unit/test_opencode_provider.py::TestGenerate::test_reasoning_rejection_retries_without_param`.
- [x] 1.5 Убедиться, что полный бэкенд-набор зелёный и не ходит в сеть; проверить `uv run pytest tests/ -q` без `OPENCODE_KEY`/`LANGSMITH_API_KEY`.
- [ ] 1.6 Добавить контрактный тест, проверяющий наличие `generate` и `generate_structured` у общих тест-двойников; проверить, что тест падает при удалении метода у двойника.

## 2. Ввести coverage-гейт

- [ ] 2.1 Добавить `scripts/check_coverage.py`, читающий `report/backend/coverage.json` и `report/frontend/coverage-summary.json`, с общими порогами (backend 75%, frontend 25%) и per-file порогами критичных модулей из спеки; проверить запуск на текущих артефактах — скрипт должен показать конкретные нарушения.
- [ ] 2.2 Подключить `scripts/check_coverage.py` в цель `make coverage` и пробрасывать его код возврата; проверить, что при покрытии ниже порога `make coverage` завершается ненулевым кодом, а при достижении — нулевым.
- [ ] 2.3 Доработать `scripts/build_coverage_report.py`: помечать отсутствующую сторону как «нет данных» и сигнализировать об ошибке; проверить, временно удалив `report/frontend/coverage-summary.json`.
- [ ] 2.4 Описать пороги и команды проверки в `README.md` (или `docs/testing.md`); проверить, что документированные команды выполняются как написано.

## 3. Покрыть критичные backend-модули

- [ ] 3.1 Добавить тесты `backend/src/db/repository.py` (успешные выборки/записи и ошибка БД); проверить покрытие файла не ниже 60% через `report/backend/coverage.json`.
- [ ] 3.2 Добавить тесты `backend/src/db/writer.py` и `backend/src/db/database.py` (успешная запись, ошибка соединения); проверить покрытие каждого не ниже 60%.
- [ ] 3.3 Добавить тесты `backend/src/features/chat/domain/ingest.py` и `backend/src/features/chat/infrastructure/qdrant.py` (индексация, пустой документ, недоступность Qdrant); проверить покрытие каждого не ниже 60%.
- [ ] 3.4 Добавить тесты `backend/src/features/chat/domain/interview_docx.py` (нормальный docx, битый/пустой файл); проверить покрытие не ниже 60%.
- [ ] 3.5 Добавить тесты `backend/src/main.py` и `backend/src/core/exceptions.py` (lifespan, обработчики ошибок); проверить покрытие каждого не ниже 60%.

## 4. Покрыть критичный frontend

- [ ] 4.1 Добавить helper для фейкового `fetch`/API-клиента и сброса состояния в `afterEach`; проверить, что существующие frontend-тесты проходят с ним.
- [ ] 4.2 Добавить тесты хуков `useChat` и `useQuiz` (успех, ошибка, загрузка) через `renderHook`; проверить покрытие каждого не ниже 50%.
- [ ] 4.3 Добавить тесты хуков `useSobes` и `useDesign` (старт, ответ, ошибка) через `renderHook`; проверить покрытие каждого не ниже 50%.
- [ ] 4.4 Добавить тесты `App`, `AppShell` и `UserContext` (выбор режима, смена пользователя, восстановление состояния); проверить покрытие каждого не ниже 50%.
- [ ] 4.5 Добавить тесты `StatsView`, `StatsButton` и `FeatureHeader` (загрузка, пустая статистика, ошибка); проверить покрытие `StatsView` не ниже 50% и прохождение `npm test`.
- [ ] 4.6 Проверить итоговое покрытие frontend не ниже 25% через `frontend/coverage/coverage-summary.json`.

## 5. Интеграционная проверка

- [ ] 5.1 Прогнать `make lint`, `make typecheck`, `make test` и `make coverage`; убедиться, что все команды успешны, а `report/index.html` содержит актуальные проценты и соблюдённые пороги.
- [ ] 5.2 Выполнить ручной smoke-прогон генерации через реальные Ollama и (при наличии ключа) OpenCode Zen; убедиться, что `generate` и `generate_structured` возвращают непустые результаты.

## Workflow follow-up

- Синхронизировать main-спеку `quality-gates` из delta после реализации.
- Заархивировать change после прохождения ревью и проверок.
