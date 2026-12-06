# Spec Delta: Quality gates

## Purpose

Определяет контракт автоматической проверки качества репозитория: какой тестовый прогон считается валидным, как тесты изолируются от внешних сервисов, как измеряется покрытие и какие модули обязаны иметь регрессионную защиту.

## ADDED Requirements

### Requirement: Герметичный и зелёный тестовый прогон

Бэкенд- и фронтенд-наборы тестов SHALL завершаться успешно в чистом окружении без доступа к реальным Ollama, OpenCode Zen, Qdrant, PostgreSQL и LangSmith.

#### Scenario: Прогон без секретов и внешних сервисов
- **WHEN** выполняются `uv run pytest tests/ -q` и `npm test` без `OPENCODE_KEY`, `LANGSMITH_API_KEY` и без запущенных Ollama/Qdrant/PostgreSQL
- **THEN** все тесты проходят
- **AND** тестовый прогон не отправляет HTTP-запросы к реальным LLM-провайдерам и LangSmith

#### Scenario: Провал теста ломает гейт
- **WHEN** хотя бы один тест завершается ошибкой
- **THEN** команда тестов возвращает ненулевой код возврата
- **AND** вывод содержит имя упавшего теста

### Requirement: Тестовые двойники соответствуют контракту LLM-провайдера

Двойники LLM в тестах SHALL реализовывать те же методы, которые вызывает продуктовый код, и возвращать доменные Pydantic-модели вместо JSON-строк.

#### Scenario: Вызов structured output
- **WHEN** продуктовый код вызывает `generate_structured` у тестового двойника
- **THEN** двойник возвращает экземпляр запрошенной Pydantic-схемы (`ScoreResult`, `DesignScore`, `ClassificationBatch`)
- **AND** тест не зависит от ручного разбора JSON-строки

#### Scenario: Деградация при отсутствии structured-ответа
- **WHEN** тестовый двойник возвращает `None` из `generate_structured`
- **THEN** вызывающий код детерминированно деградирует по своему контракту (например, score `0` или тема `other`)
- **AND** повторные попытки ограничены числом, заданным продуктовым кодом

### Requirement: Единый отчёт покрытия backend и frontend

Команда `make coverage` SHALL собирать покрытие обоих приложений за один запуск и формировать единый HTML-отчёт.

#### Scenario: Успешная сборка отчёта
- **WHEN** выполняются `make coverage-backend` и `make coverage-frontend`
- **THEN** создаются `report/backend/coverage.json`, `report/frontend/coverage-summary.json` и `report/index.html`
- **AND** `report/index.html` содержит итоговые проценты покрытия backend и frontend

#### Scenario: Отсутствующий артефакт покрытия
- **WHEN** покрытие одной из сторон не было собрано
- **THEN** `report/index.html` явно помечает эту сторону как «нет данных»
- **AND** `make coverage` возвращает ненулевой код возврата

### Requirement: Пороги покрытия как обязательный гейт

Покрытие строк SHALL проверяться раздельно для backend и frontend, и прогон SHALL завершаться ошибкой при значении ниже согласованного порога.

#### Scenario: Покрытие удовлетворяет порогам
- **WHEN** покрытие строк backend не ниже 75% и frontend не ниже 25%
- **THEN** `make coverage` завершается успешно

#### Scenario: Покрытие ниже порога
- **WHEN** покрытие строк backend ниже 75% или frontend ниже 25%
- **THEN** `make coverage` возвращает ненулевой код возврата
- **AND** вывод показывает фактическое и требуемое значение для нарушенной стороны

### Requirement: Регрессионная защита критичных модулей

Критичные модули SHALL иметь автоматические тесты, покрывающие их основной путь и хотя бы одну ошибку/деградацию, с покрытием строк не ниже 60% для backend и 50% для frontend.

#### Scenario: Критичный backend-модуль покрыт
- **WHEN** собирается покрытие backend
- **THEN** `backend/src/db/repository.py`, `backend/src/db/writer.py`, `backend/src/db/database.py`, `backend/src/features/chat/domain/ingest.py`, `backend/src/features/chat/infrastructure/qdrant.py`, `backend/src/features/chat/domain/interview_docx.py`, `backend/src/main.py` и `backend/src/core/exceptions.py` имеют покрытие не ниже 60%
- **AND** для каждого из них есть тест успешного пути и тест ошибки/недоступности зависимости

#### Scenario: Критичный frontend-модуль покрыт
- **WHEN** собирается покрытие frontend
- **THEN** хуки `useChat`, `useQuiz`, `useSobes`, `useDesign`, а также `App`, `AppShell`, `UserContext` и `StatsView` имеют покрытие не ниже 50%
- **AND** для каждого из них есть тест основного сценария и тест состояния ошибки/загрузки
