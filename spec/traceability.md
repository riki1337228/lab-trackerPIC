# Матриця простежуваності - Lab Tracker v1.0

Початкова версія (ЛР №2). Вимоги й критерії — у [srs.tex](srs.tex),
сценарії — у [features/](features/) (теги `@SC-xx @REQ-…`). Колонку «Тікети» заповнено в ЛР №3: номери GitHub Issues
(`#n` = тікет `LT-n`, див. [docs/plan/backlog.md](../docs/plan/backlog.md)) у порядку Test → Gate → Feature → Verification.
Тікети, що стосуються всіх вимог (PLAN-GATE #1, валідація #25, RELEASE-GATE #26, матриця #24, PDF SRS #27), у рядках не повторюються.

Колонку «API operations» додано в ЛР №4 з розширення `x-req-ids` у [api/openapi.yaml](api/openapi.yaml); REQ-F-025 і REQ-NF-009 — з адендуму [ADD-001](addenda/ADD-001-local-api.md). Нагадування (REQ-F-016) через API не надається (ADD-001).

Колонки «Тести», «Код», «Документація» заповнено в ЛР №5. Тести — у `tests/unit/` (ядро) і `tests/api/` (справжній HTTP-сервер; **кожна відповідь у кожному API-тесті звіряється з контрактом**), код — у `src/labtracker/`. Рядки REQ-NF-010, NF-011 додано адендумом [ADD-002](addenda/ADD-002-action-log.md), уточнення контракту — [ADD-003](addenda/ADD-003-contract-clarifications.md), REQ-F-026, F-027, NF-012 — [ADD-004](addenda/ADD-004-status-history.md). Стан тестів: 130/130 ([logs/verification.md](../logs/verification.md)).

У ЛР №6 матрицю доповнено. Колонка «Елемент інтерфейсу» - це операція REST API (operationId із [api/openapi.yaml](api/openapi.yaml)), бо інтерфейс системи - API (CLI не реалізовано, примітка ³). Колонка «Документація» тепер посилається на розділи документації користувача й розробника: **UG §n** - розділ [docs/user-guide.md](../docs/user-guide.md); **README «…»** - розділ [README.md](../README.md); **Sphinx `…`** - об'єкт довідника Python API (`docs/sphinx`, збирається з docstring-ів). Попередні посилання на `docs/architecture.md` охоплює опис будови системи загалом. Відповідність документації коду перевіряють `tests/contract/docs_check.py` і `tests/contract/user_guide_check.py` ([logs/docs-verification.md](../logs/docs-verification.md)); матрицю автоматично перевіряє аудит ([logs/traceability-audit.md](../logs/traceability-audit.md)).

| Вимога | Коротко | Критерій прийняття | BDD-сценарії | Тікети | Тести | Код | Елемент інтерфейсу (операція API) | Документація (розділ) |
|---|---|---|---|---|---|---|---|---|
| REQ-F-001 | Додавання дисципліни | AC-F-001 | SC-01, SC-02 | #11, #15, #16, #20 | `api/test_disciplines`, `unit/test_model_ordering` | `model`, `service`, `api/server` | `createDiscipline` | UG §2; Sphinx `Service.create_discipline` |
| REQ-F-002 | Список дисциплін | AC-F-002 | — | #11, #15, #16, #20 | `api/test_disciplines` | `service` | `listDisciplines` | UG §2; Sphinx `Service.list_disciplines` |
| REQ-F-003 | Видалення дисципліни | AC-F-003 | SC-03, SC-27 | #29, #11, #15, #16, #20 | `api/test_disciplines` | `service`, `api/server` (`confirm`) | `deleteDiscipline` | UG §2, §9; Sphinx `Service.delete_discipline` |
| REQ-F-004 | Додавання роботи | AC-F-004 | SC-04, SC-05 | #12, #15, #17, #20 | `api/test_labs` | `model`, `service` | `createLab` | UG §3; Sphinx `Service.create_lab` |
| REQ-F-005 | Редагування роботи | AC-F-005 | SC-06 | #12, #15, #17, #20 | `api/test_labs` | `service` | `updateLab` | UG §3; Sphinx `Service.update_lab` |
| REQ-F-006 | Видалення роботи | AC-F-006 | — | #12, #15, #17, #20 | `api/test_labs` | `service` | `deleteLab` | UG §3, §9; Sphinx `Service.delete_lab` |
| REQ-F-007 | Список робіт | AC-F-007 | — | #12, #15, #17, #20 | `api/test_labs` | `service`, `ordering` | `listLabs`, `listDisciplineLabs` | UG §3; Sphinx `Service.list_labs` |
| REQ-F-008 | Картка роботи | AC-F-008 | — | #12, #15, #17, #20 | `api/test_labs` | `service` | `getLab` | UG §3 (картка); Sphinx `Service.get_lab` |
| REQ-F-009 | Зміна стану | AC-F-009 | SC-07, SC-08 | #6, #7, #9, #10 | `unit/test_lifecycle`, `api/test_lifecycle_api` | `lifecycle`, `service` | `changeStatus` | UG §4; Sphinx `Service.change_status`, `lifecycle.apply_transition` |
| REQ-F-010 | «Повернута» лише зі «Здана» | AC-F-010 | SC-09 | #6, #7, #9, #10 | `unit/test_lifecycle`, `api/test_lifecycle_api` | `lifecycle` | `changeStatus` | UG §4 (таблиця переходів); Sphinx `lifecycle.apply_transition` |
| REQ-F-011 | Захист з балами | AC-F-011 | SC-10, SC-11, SC-12, SC-23 | #6, #7, #9, #10 | `unit/test_lifecycle`, `api/test_lifecycle_api` | `lifecycle` | `changeStatus` | UG §4 (захист з балами); Sphinx `lifecycle.apply_transition` |
| REQ-F-012 | Скасування переходу | AC-F-012 | SC-13, SC-14 | #6, #7, #9, #10 | `unit/test_lifecycle`, `api/test_lifecycle_api` | `lifecycle`, `service` | `undoTransition` | UG §5; Sphinx `Service.undo`, `lifecycle.apply_undo` |
| REQ-F-013 | Ознака прострочення | AC-F-013 | SC-15, SC-16 | #13, #15, #18, #20 | `unit/test_lifecycle`, `api/test_overview` | `lifecycle` | `listLabs`, `listDisciplineLabs`, `getLab`, `getOverview` | UG §3, §6; Sphinx `lifecycle.is_overdue` |
| REQ-F-014 | Огляд: прострочені, повернуті, найближчі | AC-F-014 | SC-17, SC-18, SC-24 | #13, #15, #18, #20 | `api/test_overview` | `service` | `getOverview` | UG §6; Sphinx `Service.overview` |
| REQ-F-015 | Підсумок дисципліни | AC-F-015 | SC-19 | #13, #15, #18, #20 | `api/test_overview` | `service` | `getDisciplineSummary`, `listSummaries` | UG §7; Sphinx `Service.summary` |
| REQ-F-016 | Щоденне нагадування | AC-F-016 | SC-20, SC-21, SC-25 | #14, #15, #19, #20 | — ³ | — ³ | — (лише CLI) | UG §12 (немає в API) |
| REQ-F-017 | Збереження даних | AC-F-017 | — | #5, #7, #8, #10 | `unit/test_storage` | `storage` | операції, що змінюють дані: `createDiscipline`, `renameDiscipline`, `deleteDiscipline`, `createLab`, `updateLab`, `deleteLab`, `changeStatus`, `undoTransition` | UG §11; README «Налаштування»; Sphinx `JsonStore` |
| REQ-F-018 | Перший запуск | AC-F-018 | — | #5, #7, #8, #10 | `unit/test_storage`, `api/test_disciplines` | `storage` | усі операції читання на відсутньому файлі (порожні списки); змінна `LABTRACKER_DATA` | UG §11; README «Налаштування»; Sphinx `JsonStore.load` |
| REQ-F-019 | Пошкоджений файл | AC-F-019 | SC-22 | #5, #7, #8, #10 | `unit/test_storage`, `api/test_errors_and_journal` | `storage`, `service`, `api/server` | усі операції: відповідь 500 `data_file_invalid` | UG §10 (`data_file_invalid`), §11; Sphinx `JsonStore.load` |
| REQ-F-020 | Некоректне введення | AC-F-020 | — | #12, #15, #3, #17, #20 | `api/test_labs`, `api/test_disciplines` | `model`, `service`, `api/server`, `errors` | `createLab`, `updateLab` | UG §10; Sphinx `DomainError` |
| REQ-F-021 | Перейменування дисципліни | AC-F-021 | SC-26 | #11, #15, #16, #20 | `api/test_disciplines` | `service` | `renameDiscipline` | UG §2; Sphinx `Service.rename_discipline` |
| REQ-F-022 | Пошук дисципліни без регістру | AC-F-022 | SC-02 | #11, #15, #16, #20 | `api/test_disciplines`, `unit/test_model_ordering` | `model` (`same_name`) | `createDiscipline`, `renameDiscipline`, `getDisciplineSummary`, `listDisciplineLabs`, `createLab` | UG §2; Sphinx `model.same_name` |
| REQ-F-023 | Порядок за українською абеткою | AC-F-023 | — | #11, #15, #16, #20 | `unit/test_model_ordering`, `api/test_disciplines` | `ordering` | `listDisciplines`, `listSummaries`, `listLabs` | UG §2, §3; Sphinx `ordering.ukr_key` |
| REQ-F-024 | Назви станів, «—» для відсутніх значень | AC-F-024 | SC-04 | #29, #12, #15, #17, #20 | `api/test_labs` | `lifecycle`, `service` (подання ADD-001 §4) | `getLab` | UG §3 (null), §4 (назви станів); ADD-001 §4 |
| REQ-F-025 | Локальний REST API (ADD-001, ADD-003) | AC-F-025 | — | #29, #31, #15, #30, #32, #22, #34 | усі `tests/api/*` (звірка з контрактом), `tests/contract/live_contract_check.py` | `api/server`, `api/__main__` | усі операції (контракт) | README «Запуск»; UG §1; `docs/reference/rest-api.html`; Sphinx `labtracker.api.server` |
| REQ-F-026 | Запис історії станів (ADD-004) | AC-F-026 | — | #35 | `api/test_history`, `unit/test_history_storage` | `model` (`StatusChange`), `service` (`_apply`), `storage` | `changeStatus`, `undoTransition` (запис), `getLabHistory` (перегляд записів) | UG §8; Sphinx `StatusChange`, `Service.change_status`, `Service.undo` |
| REQ-F-027 | Перегляд історії станів (ADD-004) | AC-F-027 | — | #35 | `api/test_history` | `service` (`lab_history`), `api/server` | `getLabHistory` | UG §8; Sphinx `Service.lab_history` |
| REQ-NF-001 | Продуктивність ≤ 1 с | AC-NF-001 | — | #21, #4, #22 | — ⁴ | — ⁴ | — ⁴ | — ⁴ |
| REQ-NF-002 | Цілісність при збоях | AC-NF-002 | — | #5, #7, #8, #10 | `unit/test_storage` (`AtomicWrite`) | `storage` | операції, що змінюють дані: `createDiscipline`, `renameDiscipline`, `deleteDiscipline`, `createLab`, `updateLab`, `deleteLab`, `changeStatus`, `undoTransition` (атомарний запис) | UG §11; Sphinx `JsonStore.save` |
| REQ-NF-003 | Windows + Linux, Python ≥ 3.11 | AC-NF-003 | — | #3, #4, #22 | — ⁴ (прогін лише на Windows, Python 3.13) | уся система: лише стандартна бібліотека | — ⁵ | README «Вимоги», «Встановлення» |
| REQ-NF-004 | Без мережі | AC-NF-004 | — | #29, #28, #15, #8, #22 | `api/test_errors_and_journal` (`test_bound_to_loopback`), огляд коду | `api/server` (`HOST`) | — ⁵ | README «Запуск»; `docs/architecture.md` |
| REQ-NF-005 | Українська мова, формати дат | AC-NF-005 | — | #29, #28, #15, #16, #17, #18, #19, #22 | усі негативні `tests/api/*` (хелпер `error`) | `service`, `model`, `api/server` | усі операції: ISO-дати, `message` українською (ADD-001 §4) | UG §10; ADD-001 §4 |
| REQ-NF-006 | Довідка й повідомлення про помилки | AC-NF-006 | SC-09² | #29, #28, #15, #3, #16, #17, #18, #19, #22, #23 | `unit/test_lifecycle`, `api/test_lifecycle_api` (повідомлення); довідка CLI — ³ | `lifecycle`, `service`, `errors` | усі операції: єдина модель `Error` | UG §10 (усі 12 кодів); `docs/reference/rest-api.html` |
| REQ-NF-007 | Терміни глосарію в коді, тести переходів | AC-NF-007 | — | #2, #6, #9 | `unit/test_lifecycle` (25 пар) | `lifecycle` | коди станів у полях `status`, `previous_status`, `from`, `to` відповідей | `docs/coding-convention.md` «Термінологія»; UG §4 |
| REQ-NF-008 | Тестованість (дата, шлях) | AC-NF-008 | — | #2, #3 | `unit/test_config` | `config` | змінні середовища `LABTRACKER_TODAY`, `LABTRACKER_DATA` | README «Налаштування»; Sphinx `labtracker.config` |
| REQ-NF-009 | API лише на 127.0.0.1 (ADD-001) | AC-NF-009 | — | #29, #31, #15, #30, #32, #22 | `api/test_errors_and_journal`, `unit/test_config` | `api/server`, `config` | усі операції (лише 127.0.0.1) | README «Запуск», «Налаштування»; Sphinx `config.port` |
| REQ-NF-010 | Журнал дій (ADD-002) | AC-NF-010 | — | #33 | `unit/test_journal`, `api/test_errors_and_journal`, `api/test_history` | `journal`, `service`, `api/server` | усі операції (`http.request`, `request.rejected`) | UG §11; README «Налаштування»; Sphinx `labtracker.journal` |
| REQ-NF-011 | Звіт по журналу (ADD-002) | AC-NF-011 | — | #33 | `unit/test_journal`, `api/test_errors_and_journal` | `logreport` | команда `python -m labtracker.logreport` | UG §11; README «Налаштування»; Sphinx `labtracker.logreport` |
| REQ-NF-012 | Сумісність файлу даних, формат 2 (ADD-004) | AC-NF-012 | — | #35 | `unit/test_history_storage`, `unit/test_storage`, `api/test_history` | `storage` | усі операції (читання версій 1 і 2) | UG §8; Sphinx `labtracker.storage` |

¹ Старий `src/statuses.py` (з ЛР №1) суперечив REQ-F-009 і REQ-F-012. У ЛР №5 його та тест `tests/test_statuses.py` видалено й замінено модулем `lifecycle` з тестами за SRS (ризик R-06).

² Сценарій перевіряє лише клас «недозволений перехід»; інші класи помилок —
модульними тестами за AC-NF-006.

³ CLI (зокрема нагадування REQ-F-016 і довідка) не входить в обсяг ЛР №5 за рішенням людини; тікети залишаються відкритими.

⁴ Не перевірено в ЛР №5: AC-NF-001 сформульовано для команд CLI; запуск на Linux потребує CI (див. [logs/verification.md](../logs/verification.md), розділ 4).

⁵ Вимога не має власного елемента інтерфейсу: вона стосується платформи (NF-003) або властивості всієї системи (NF-004, без мережі); перевіряється тестами й оглядом коду.

Вимоги без BDD-сценарію перевіряються безпосередньо за критерієм прийняття
(модульні/інтеграційні тести).
