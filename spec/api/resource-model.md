# Модель REST-ресурсів Lab Tracker API

Джерела: SRS `spec-v1.0` і адендум [ADD-001](../addenda/ADD-001-local-api.md) (REQ-F-025, REQ-NF-009). Контракт — [openapi.yaml](openapi.yaml).
Базова адреса: `http://127.0.0.1:8765` (лише локально, REQ-NF-009).

## 1. Функціональні вимоги, доступні через API (крок 1)

| Вимоги | Через API | Примітка |
|---|---|---|
| REQ-F-001…F-008, F-021…F-023 | так | Дисципліни й роботи |
| REQ-F-009…F-012 | так | Стани, бали, скасування |
| REQ-F-013…F-015 | так | Прострочення, огляд, підсумок |
| REQ-F-017…F-020 | так, опосередковано | Зберігання; некоректне введення → 400; пошкоджений файл → 500 `data_file_invalid` |
| REQ-F-024 | так, у формі ADD-001 §4 | Коди станів, `null` замість «—» |
| REQ-F-016 (нагадування) | **ні** | Лише CLI (рішення людини в ADD-001) |

## 2. Ресурси предметної області (крок 2)

Назви ресурсів і полів відповідають кодам глосарію SRS (`discipline`, `lab`, `number`, `deadline`, `status`, `previous_status`, `max_score`, `score`, `overdue`).

| Ресурс | Термін глосарію | Ідентифікація | Представлення |
|---|---|---|---|
| Дисципліна | Дисципліна (`discipline`) | Назва — без урахування регістру й крайніх пробілів (REQ-F-022) | `Discipline` |
| Лабораторна робота | Лабораторна робота (`lab`) | Назва дисципліни + номер (`number`) | `Lab` |
| Перехід | Перехід, скасування переходу (`undo`) | Дія над роботою | `TransitionRequest` → `Lab` |
| Огляд | Огляд робіт, що потребують уваги | Один на систему | `Overview` |
| Підсумок | Підсумок дисципліни | Один на дисципліну | `Summary` |

Внутрішніх ідентифікаторів (індексів, шляхів до файлу, службових полів формату JSON) API не розкриває.

## 3. URI та HTTP-методи (кроки 3–4) і зв'язок з REQ-ID (крок 7)

Правила кодів стану (єдині для всього API):
- **200 / 201 / 204** — успіх (201 — створення з заголовком `Location`, 204 — видалення);
- **400** `invalid_value` / `missing_field` — запит некоректний сам по собі, незалежно від даних (тип, формат, порожнє значення; REQ-F-020);
- **404** `not_found` — дисципліну чи роботу не знайдено;
- **409** — коректний запит конфліктує з поточними даними: дублікат, недозволений перехід, потрібне підтвердження, бали понад максимум тощо;
- **500** `data_file_invalid` — файл даних пошкоджено (REQ-F-019), без шляху до файлу (ADD-001 §4).

| № | operationId | Метод і URI | Вимоги | Успіх | Помилки |
|---|---|---|---|---|---|
| 1 | listDisciplines | `GET /disciplines` | F-002, F-023 | 200 | 500 |
| 2 | createDiscipline | `POST /disciplines` | F-001, F-022 | 201 | 400, 409 `already_exists`, 500 |
| 3 | renameDiscipline | `PATCH /disciplines/{discipline}` | F-021, F-022 | 200 | 400, 404, 409 `already_exists`, 500 |
| 4 | deleteDiscipline | `DELETE /disciplines/{discipline}?confirm=` | F-003 | 204 | 404, 409 `confirmation_required`, 500 |
| 5 | getDisciplineSummary | `GET /disciplines/{discipline}/summary` | F-015, F-022 | 200 | 404, 500 |
| 6 | listSummaries | `GET /summary` | F-015, F-023 | 200 | 500 |
| 7 | listLabs | `GET /labs?discipline=` | F-007, F-013, F-023 | 200 | 404, 500 |
| 8 | listDisciplineLabs | `GET /disciplines/{discipline}/labs` | F-007, F-013 | 200 | 404, 500 |
| 9 | createLab | `POST /disciplines/{discipline}/labs` | F-004, F-020 | 201 | 400, 404, 409 `already_exists`, 500 |
| 10 | getLab | `GET /disciplines/{discipline}/labs/{number}` | F-008, F-013, F-024 | 200 | 400, 404, 500 |
| 11 | updateLab | `PATCH /disciplines/{discipline}/labs/{number}` | F-005, F-020 | 200 | 400, 404, 409 `already_exists` / `max_score_below_score`, 500 |
| 12 | deleteLab | `DELETE /disciplines/{discipline}/labs/{number}` | F-006 | 204 | 400, 404, 500 |
| 13 | changeStatus | `POST /disciplines/{discipline}/labs/{number}/transitions` | F-009, F-010, F-011 | 200 | 400, 404, 409 `transition_not_allowed` / `max_score_required` / `score_out_of_range`, 500 |
| 14 | undoTransition | `POST /disciplines/{discipline}/labs/{number}/undo` | F-012 | 200 | 400, 404, 409 `undo_unavailable`, 500 |
| 15 | getOverview | `GET /overview` | F-013, F-014 | 200 | 500 |

Усі операції підпадають під REQ-F-025 (контракт API) і REQ-NF-009 (лише 127.0.0.1). Кожна операція в `openapi.yaml` має розширення `x-req-ids` з тими самими ID.

**Чому переходи — окремий ресурс-дія, а не `PATCH status`.** Зміна стану має власні правила (таблиця переходів, обов'язкові бали, запам'ятовування попереднього стану для `undo`), тому вона відокремлена від редагування атрибутів (`PATCH /labs/{number}` не змінює `status`). Це прямо відповідає розділенню REQ-F-005 і REQ-F-009.

## 4. Схеми (крок 5) і модель помилки (крок 6)

Схеми визначено в `components.schemas` файлу `openapi.yaml`: `Discipline`, `DisciplineCreate`, `DisciplineRename`, `Lab`, `LabCreate`, `LabUpdate`, `Status`, `TransitionRequest`, `Overview`, `Summary`, `Error`.

**Єдина модель помилки** `Error` для всіх кодів 4xx/5xx:

```json
{
  "code": "transition_not_allowed",
  "message": "Перехід «Виконується» → «Повернута на доопрацювання» не дозволено. Дозволені переходи: submitted, defended.",
  "details": { "current_status": "in_progress", "allowed": ["submitted", "defended"] }
}
```

| `code` | HTTP | Клас помилки REQ-NF-006 |
|---|---|---|
| `invalid_value`, `missing_field` | 400 | некоректне значення (у `details`: `field`, `expected`) |
| `not_found` | 404 | об'єкт не знайдено |
| `already_exists` | 409 | дублікат |
| `transition_not_allowed` | 409 | недозволений перехід (у `details`: поточний стан і перелік дозволених) |
| `max_score_required`, `score_out_of_range`, `max_score_below_score`, `undo_unavailable`, `confirmation_required` | 409 | порушення правил моделі даних / життєвого циклу |
| `data_file_invalid` | 500 | помилка файлу даних (без шляху — ADD-001 §4) |
