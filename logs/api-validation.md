# Валідація контракту і перевірка через mock API (ЛР № 4, кроки 9–13)

**Дата:** 2026-12-06 · **Контракт:** `spec/api/openapi.yaml` (OpenAPI 3.0.3) · **Сценарії:** `tests/contract/mock_scenarios.py`

## 1. Автоматична валідація (крок 9)

| Прогін | Інструмент | Результат |
|---|---|---|
| 1 (перша версія) | Redocly CLI 1.34.3, правила `recommended` | ❌ **21 помилка, 8 попереджень** |
| 1 (перша версія) | openapi-spec-validator 0.7.1 | ❌ структурна помилка (відповідь `204` видалення дисципліни) |
| Фінальний | Redocly CLI 1.34.3 з `spec/api/redocly.yaml` | ✅ **valid**, 3 обґрунтовані попередження |
| Фінальний | openapi-spec-validator 0.7.1 | ✅ **OK** |

Команди:
```
npx @redocly/cli@1.34.3 lint spec/api/openapi.yaml --config spec/api/redocly.yaml
python -m openapi_spec_validator spec/api/openapi.yaml
```

**Що знайшли валідатори і як виправлено:**

| Знахідка | Причина | Виправлення |
|---|---|---|
| 6 × `struct` — «Property … is not expected here» | Коми всередині неекранованих описів у YAML flow-синтаксисі `{ … }` розбивали опис на ключі | Описи взято в лапки |
| 15 × `security-defined` | Не задекларовано схему безпеки | Явно задано `security: []`: автентифікації немає навмисно (REQ-NF-009, C4) |
| `tag-description` × 4, `info-license-strict` | Немає описів тегів; неповна ліцензія | Додано описи тегів; ліцензію прибрано (правило вимкнено в `redocly.yaml` з обґрунтуванням) |
| `operation-4xx-response` × 3 (залишено як попередження) | `GET /disciplines`, `/summary`, `/overview` не мають параметрів і тіла, тому клієнтська помилка неможлива | Штучні 4xx не додаються, щоб не вводити поведінку поза SRS; обґрунтування — у `redocly.yaml` |

## 2. Mock API (крок 10)

Mock запущено без жодного серверного коду, безпосередньо з контракту:
```
npx @stoplight/prism-cli@5.12.0 mock spec/api/openapi.yaml -h 127.0.0.1 -p 4010
```
Prism відповідає прикладами з контракту, перевіряє запити за схемами (некоректний запит → задокументована відповідь `400`), а заголовок `Prefer: code=…, example=…` дозволяє обрати конкретну задокументовану відповідь.

## 3. Перевірка контракту через mock (кроки 11–13)

Сценарії: **14 позитивних (P) і 19 негативних (N)**. Кожна відповідь перевіряється за схемою з `openapi.yaml` (OAS 3.0 з `nullable`): код стану, тип вмісту, структура тіла, поле `code` у помилці, наявність `Location` для 201. Для N-19 окремо перевіряється, що відповідь не розкриває шлях до файлу (ADD-001 §4).

**Обмеження mock.** Mock не містить бізнес-логіки. Сценарії, що залежать від даних (дублікати, недозволені переходи, повторне скасування), обирають задокументовану відповідь через `Prefer`. Так підтверджується, що контракт **оголошує** цю відповідь у правильній формі, а саму логіку перевірять контрактні тести реалізації (#31) у ЛР № 5. Негативні сценарії без `Prefer` (N-01, N-02, N-06, N-07, N-09, N-10, N-15, N-16) mock відхиляє сам за схемою запиту.

**Прогін 1:** 31/33 PASS. P-02 і P-05 повернули `500 Invalid character in header content ["Location"]`, бо приклад заголовка `Location` містив кирилицю без URL-кодування, а заголовки HTTP допускають лише ASCII. **Це дефект контракту**, який торкнувся б і реального сервера. Виправлено: у контракті явно вимагається URL-кодування (UTF-8), `format: uri-reference`, приклади закодовано (`/disciplines/%D0%9E%D0%9E%D0%9F/labs/1`).

**Прогін 2 (фінальний):**

| ID | Сценарій | Запит | Prefer | Очікується | Отримано | REQ | BDD | Результат |
|---|---|---|---|---|---|---|---|---|
| P-01 | Список дисциплін | `GET /disciplines` | — | 200 | 200 | F-002, F-023 | — | ✅ |
| P-02 | Додати дисципліну | `POST /disciplines` | — | 201 | 201 | F-001 | SC-01 | ✅ |
| P-03 | Перейменувати дисципліну | `PATCH /disciplines/ООП` | — | 200 | 200 | F-021 | SC-26 | ✅ |
| P-04 | Видалити дисципліну з роботами з confirm=true | `DELETE /disciplines/ООП?confirm=true` | — | 204 | 204 | F-003 | SC-03 | ✅ |
| P-05 | Додати роботу → стан not_started | `POST /disciplines/ООП/labs` | — | 201 | 201 | F-004 | SC-04 | ✅ |
| P-06 | Картка роботи | `GET /disciplines/ООП/labs/3` | — | 200 | 200 | F-008, F-024 | — | ✅ |
| P-07 | Видалити дедлайн роботи (null) | `PATCH /disciplines/ООП/labs/1` | — | 200 | 200 | F-005 | — | ✅ |
| P-08 | Видалити роботу | `DELETE /disciplines/ООП/labs/1` | — | 204 | 204 | F-006 | — | ✅ |
| P-09 | Список робіт дисципліни з ознакою прострочення | `GET /labs?discipline=ООП` | — | 200 | 200 | F-007, F-013 | — | ✅ |
| P-10 | Захист з балами 8 (пропуск етапів) | `POST /disciplines/ООП/labs/1/transitions` | — | 200 | 200 | F-009, F-011 | SC-10 | ✅ |
| P-11 | Скасувати останній перехід | `POST /disciplines/ООП/labs/1/undo` | — | 200 | 200 | F-012 | SC-13 | ✅ |
| P-12 | Огляд: прострочені, повернуті, найближчі | `GET /overview` | — | 200 | 200 | F-013, F-014 | SC-18 | ✅ |
| P-13 | Підсумок дисципліни | `GET /disciplines/ООП/summary` | — | 200 | 200 | F-015 | SC-19 | ✅ |
| P-14 | Підсумки всіх дисциплін | `GET /summary` | — | 200 | 200 | F-015 | — | ✅ |
| N-01 | Порожня назва дисципліни | `POST /disciplines` | — | 400 | 400 `invalid_value` | F-001, F-020 | SC-02 | ✅ |
| N-02 | Зайве поле в запиті | `POST /disciplines` | — | 400 | 400 `invalid_value` | F-020 | — | ✅ |
| N-03 | Дублікат дисципліни (без урахування регістру) | `POST /disciplines` | code=409 | 409 `already_exists` | 409 `already_exists` | F-001, F-022 | SC-02 | ✅ |
| N-04 | Видалення дисципліни з роботами без підтвердження | `DELETE /disciplines/ООП` | code=409 | 409 `confirmation_required` | 409 `confirmation_required` | F-003 | SC-03 | ✅ |
| N-05 | Неіснуюча дисципліна | `GET /disciplines/Фізика/summary` | code=404 | 404 `not_found` | 404 `not_found` | F-022 | — | ✅ |
| N-06 | Номер роботи «abc» | `POST /disciplines/ООП/labs` | — | 400 | 400 `invalid_value` | F-020 | — | ✅ |
| N-07 | Неіснуюча дата 2026-13-01 | `POST /disciplines/ООП/labs` | — | 400 | 400 `invalid_value` | F-020 | — | ✅ |
| N-08 | Дублікат номера роботи | `POST /disciplines/ООП/labs` | code=409 | 409 `already_exists` | 409 `already_exists` | F-004 | SC-05 | ✅ |
| N-09 | Номер роботи в шляху «abc» | `GET /disciplines/ООП/labs/abc` | — | 400 | 400 `invalid_value` | F-020 | — | ✅ |
| N-10 | Порожнє тіло редагування | `PATCH /disciplines/ООП/labs/1` | — | 400 | 400 `invalid_value` | F-005, F-020 | — | ✅ |
| N-11 | Максимум менший за отримані бали | `PATCH /disciplines/ООП/labs/3` | code=409, example=maxBelowScore | 409 `max_score_below_score` | 409 `max_score_below_score` | F-005 | SC-06 | ✅ |
| N-12 | Перехід in_progress → returned | `POST /disciplines/ООП/labs/2/transitions` | code=409, example=notAllowed | 409 `transition_not_allowed` | 409 `transition_not_allowed` | F-010 | SC-09 | ✅ |
| N-13 | Захист без максимального балу | `POST /disciplines/ООП/labs/2/transitions` | code=409, example=maxRequired | 409 `max_score_required` | 409 `max_score_required` | F-011 | SC-12 | ✅ |
| N-14 | Бали понад максимум | `POST /disciplines/ООП/labs/1/transitions` | code=409, example=scoreOutOfRange | 409 `score_out_of_range` | 409 `score_out_of_range` | F-011 | SC-11 | ✅ |
| N-15 | Від'ємні бали | `POST /disciplines/ООП/labs/1/transitions` | — | 400 | 400 `invalid_value` | F-011 | SC-11 | ✅ |
| N-16 | Стан «graded», якого немає в глосарії | `POST /disciplines/ООП/labs/1/transitions` | — | 400 | 400 `invalid_value` | F-009 | — | ✅ |
| N-17 | Бали при переході не в defended | `POST /disciplines/ООП/labs/1/transitions` | code=400, example=scoreNotAllowed | 400 `invalid_value` | 400 `invalid_value` | F-011 | SC-23 | ✅ |
| N-18 | Повторне скасування | `POST /disciplines/ООП/labs/1/undo` | code=409 | 409 `undo_unavailable` | 409 `undo_unavailable` | F-012 | SC-13 | ✅ |
| N-19 | Пошкоджений файл даних (без шляху у відповіді) | `GET /labs` | code=500 | 500 `data_file_invalid` | 500 `data_file_invalid` | F-019, ADD-001 | SC-22 | ✅ |

**Разом: 33/33 PASS**
