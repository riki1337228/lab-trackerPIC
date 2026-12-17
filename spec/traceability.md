# Матриця простежуваності — Lab Tracker v1.0

Початкова версія (ЛР №2). Вимоги й критерії — у [srs.tex](srs.tex),
сценарії — у [features/](features/) (теги `@SC-xx @REQ-…`). Колонку «Тікети» заповнено в ЛР №3: номери GitHub Issues
(`#n` = тікет `LT-n`, див. [docs/plan/backlog.md](../docs/plan/backlog.md)) у порядку Test → Gate → Feature → Verification.
Тікети, що стосуються всіх вимог (PLAN-GATE #1, валідація #25, RELEASE-GATE #26, матриця #24, PDF SRS #27), у рядках не повторюються.

Колонку «API operations» додано в ЛР №4 з розширення `x-req-ids` у [api/openapi.yaml](api/openapi.yaml); REQ-F-025 і REQ-NF-009 — з адендуму [ADD-001](addenda/ADD-001-local-api.md). Нагадування (REQ-F-016) через API не надається (ADD-001).

Колонки «Тести», «Код», «Документація» заповнено в ЛР №5. Тести — у `tests/unit/` (ядро) і `tests/api/` (справжній HTTP-сервер; **кожна відповідь у кожному API-тесті звіряється з контрактом**), код — у `src/labtracker/`. Рядки REQ-NF-010, NF-011 додано адендумом [ADD-002](addenda/ADD-002-action-log.md), уточнення контракту — [ADD-003](addenda/ADD-003-contract-clarifications.md), REQ-F-026, F-027, NF-012 — [ADD-004](addenda/ADD-004-status-history.md). Стан тестів: 130/130 ([logs/verification.md](../logs/verification.md)).

| Вимога | Коротко | Критерій прийняття | BDD-сценарії | Тікети | Тести | Код | Документація | API operations |
|---|---|---|---|---|---|---|---|---|
| REQ-F-001 | Додавання дисципліни | AC-F-001 | SC-01, SC-02 | #11, #15, #16, #20 | `api/test_disciplines`, `unit/test_model_ordering` | `model`, `service`, `api/server` | `docs/architecture.md` | `createDiscipline` |
| REQ-F-002 | Список дисциплін | AC-F-002 | — | #11, #15, #16, #20 | `api/test_disciplines` | `service` | `docs/architecture.md` | `listDisciplines` |
| REQ-F-003 | Видалення дисципліни | AC-F-003 | SC-03, SC-27 | #29, #11, #15, #16, #20 | `api/test_disciplines` | `service`, `api/server` (`confirm`) | ADD-003 | `deleteDiscipline` |
| REQ-F-004 | Додавання роботи | AC-F-004 | SC-04, SC-05 | #12, #15, #17, #20 | `api/test_labs` | `model`, `service` | `docs/architecture.md` | `createLab` |
| REQ-F-005 | Редагування роботи | AC-F-005 | SC-06 | #12, #15, #17, #20 | `api/test_labs` | `service` | `docs/architecture.md` | `updateLab` |
| REQ-F-006 | Видалення роботи | AC-F-006 | — | #12, #15, #17, #20 | `api/test_labs` | `service` | `docs/architecture.md` | `deleteLab` |
| REQ-F-007 | Список робіт | AC-F-007 | — | #12, #15, #17, #20 | `api/test_labs` | `service`, `ordering` | ADD-003 | `listLabs`, `listDisciplineLabs` |
| REQ-F-008 | Картка роботи | AC-F-008 | — | #12, #15, #17, #20 | `api/test_labs` | `service` | ADD-001 §4 | `getLab` |
| REQ-F-009 | Зміна стану | AC-F-009 | SC-07, SC-08 | #6, #7, #9, #10 | `unit/test_lifecycle`, `api/test_lifecycle_api` | `lifecycle`, `service` | `docs/architecture.md` | `changeStatus` |
| REQ-F-010 | «Повернута» лише зі «Здана» | AC-F-010 | SC-09 | #6, #7, #9, #10 | `unit/test_lifecycle`, `api/test_lifecycle_api` | `lifecycle` | `docs/architecture.md` | `changeStatus` |
| REQ-F-011 | Захист з балами | AC-F-011 | SC-10, SC-11, SC-12, SC-23 | #6, #7, #9, #10 | `unit/test_lifecycle`, `api/test_lifecycle_api` | `lifecycle` | `docs/architecture.md` | `changeStatus` |
| REQ-F-012 | Скасування переходу | AC-F-012 | SC-13, SC-14 | #6, #7, #9, #10 | `unit/test_lifecycle`, `api/test_lifecycle_api` | `lifecycle`, `service` | `docs/architecture.md` | `undoTransition` |
| REQ-F-013 | Ознака прострочення | AC-F-013 | SC-15, SC-16 | #13, #15, #18, #20 | `unit/test_lifecycle`, `api/test_overview` | `lifecycle` | `docs/architecture.md` | `listLabs`, `listDisciplineLabs`, `getLab`, `getOverview` |
| REQ-F-014 | Огляд: прострочені, повернуті, найближчі | AC-F-014 | SC-17, SC-18, SC-24 | #13, #15, #18, #20 | `api/test_overview` | `service` | `docs/architecture.md` | `getOverview` |
| REQ-F-015 | Підсумок дисципліни | AC-F-015 | SC-19 | #13, #15, #18, #20 | `api/test_overview` | `service` | `docs/architecture.md` | `getDisciplineSummary`, `listSummaries` |
| REQ-F-016 | Щоденне нагадування | AC-F-016 | SC-20, SC-21, SC-25 | #14, #15, #19, #20 | — ³ | — ³ | — | — (лише CLI) |
| REQ-F-017 | Збереження даних | AC-F-017 | — | #5, #7, #8, #10 | `unit/test_storage` | `storage` | `docs/architecture.md` | — |
| REQ-F-018 | Перший запуск | AC-F-018 | — | #5, #7, #8, #10 | `unit/test_storage`, `api/test_disciplines` | `storage` | `docs/architecture.md` | — |
| REQ-F-019 | Пошкоджений файл | AC-F-019 | SC-22 | #5, #7, #8, #10 | `unit/test_storage`, `api/test_errors_and_journal` | `storage`, `service`, `api/server` | `docs/architecture.md` | усі операції: відповідь 500 `data_file_invalid` |
| REQ-F-020 | Некоректне введення | AC-F-020 | — | #12, #15, #3, #17, #20 | `api/test_labs`, `api/test_disciplines` | `model`, `service`, `api/server` | ADD-003 | `createLab`, `updateLab` |
| REQ-F-021 | Перейменування дисципліни | AC-F-021 | SC-26 | #11, #15, #16, #20 | `api/test_disciplines` | `service` | `docs/architecture.md` | `renameDiscipline` |
| REQ-F-022 | Пошук дисципліни без регістру | AC-F-022 | SC-02 | #11, #15, #16, #20 | `api/test_disciplines`, `unit/test_model_ordering` | `model` (`same_name`) | `docs/architecture.md` | `createDiscipline`, `renameDiscipline`, `getDisciplineSummary`, `listDisciplineLabs`, `createLab` |
| REQ-F-023 | Порядок за українською абеткою | AC-F-023 | — | #11, #15, #16, #20 | `unit/test_model_ordering`, `api/test_disciplines` | `ordering` | `docs/architecture.md` | `listDisciplines`, `listSummaries`, `listLabs` |
| REQ-F-024 | Назви станів, «—» для відсутніх значень | AC-F-024 | SC-04 | #29, #12, #15, #17, #20 | `api/test_labs` | `lifecycle`, `service` (подання ADD-001 §4) | ADD-001 §4 | `getLab` |
| REQ-F-025 | Локальний REST API (ADD-001, ADD-003) | AC-F-025 | — | #29, #31, #15, #30, #32, #22, #34 | усі `tests/api/*` (звірка з контрактом), `tests/contract/live_contract_check.py` | `api/server`, `api/__main__` | `spec/api/openapi.yaml` 1.2.0 | усі операції (контракт) |
| REQ-F-026 | Запис історії станів (ADD-004) | AC-F-026 | — | #35 | `api/test_history`, `unit/test_history_storage` | `model` (`StatusChange`), `service` (`_apply`), `storage` | ADD-004 | `changeStatus`, `undoTransition` (запис) |
| REQ-F-027 | Перегляд історії станів (ADD-004) | AC-F-027 | — | #35 | `api/test_history` | `service` (`lab_history`), `api/server` | ADD-004 | `getLabHistory` |
| REQ-NF-001 | Продуктивність ≤ 1 с | AC-NF-001 | — | #21, #4, #22 | — ⁴ | — | — | — |
| REQ-NF-002 | Цілісність при збоях | AC-NF-002 | — | #5, #7, #8, #10 | `unit/test_storage` (`AtomicWrite`) | `storage` | `docs/architecture.md` | — |
| REQ-NF-003 | Windows + Linux, Python ≥ 3.11 | AC-NF-003 | — | #3, #4, #22 | — ⁴ (прогін лише на Windows, Python 3.13) | уся система: лише стандартна бібліотека | `docs/architecture.md` | — |
| REQ-NF-004 | Без мережі | AC-NF-004 | — | #29, #28, #15, #8, #22 | `api/test_errors_and_journal` (`test_bound_to_loopback`), огляд коду | `api/server` (`HOST`) | `docs/architecture.md` | — |
| REQ-NF-005 | Українська мова, формати дат | AC-NF-005 | — | #29, #28, #15, #16, #17, #18, #19, #22 | усі негативні `tests/api/*` (хелпер `error`) | `service`, `model`, `api/server` | ADD-001 §4 | усі операції: ISO-дати, `message` українською (ADD-001 §4) |
| REQ-NF-006 | Довідка й повідомлення про помилки | AC-NF-006 | SC-09² | #29, #28, #15, #3, #16, #17, #18, #19, #22, #23 | `unit/test_lifecycle`, `api/test_lifecycle_api` (повідомлення); довідка CLI — ³ | `lifecycle`, `service` | `spec/api/openapi.yaml` | усі операції: єдина модель `Error` |
| REQ-NF-007 | Терміни глосарію в коді, тести переходів | AC-NF-007 | — | #2, #6, #9 | `unit/test_lifecycle` (25 пар) | `lifecycle` | `docs/architecture.md` | — |
| REQ-NF-008 | Тестованість (дата, шлях) | AC-NF-008 | — | #2, #3 | `unit/test_config` | `config` | `docs/architecture.md` | — |
| REQ-NF-009 | API лише на 127.0.0.1 (ADD-001) | AC-NF-009 | — | #29, #31, #15, #30, #32, #22 | `api/test_errors_and_journal`, `unit/test_config` | `api/server`, `config` | `spec/api/openapi.yaml` | усі операції (лише 127.0.0.1) |
| REQ-NF-010 | Журнал дій (ADD-002) | AC-NF-010 | — | #33 | `unit/test_journal`, `api/test_errors_and_journal`, `api/test_history` | `journal`, `service`, `api/server` | ADD-002, `logs/tdd-journal.md` (аналіз) | усі операції (`http.request`, `request.rejected`) |
| REQ-NF-011 | Звіт по журналу (ADD-002) | AC-NF-011 | — | #33 | `unit/test_journal`, `api/test_errors_and_journal` | `logreport` | ADD-002 | — |
| REQ-NF-012 | Сумісність файлу даних, формат 2 (ADD-004) | AC-NF-012 | — | #35 | `unit/test_history_storage`, `unit/test_storage`, `api/test_history` | `storage` | ADD-004 | усі операції (читання версій 1 і 2) |

¹ Старий `src/statuses.py` (з ЛР №1) суперечив REQ-F-009 і REQ-F-012. У ЛР №5 його та тест `tests/test_statuses.py` видалено й замінено модулем `lifecycle` з тестами за SRS (ризик R-06).

² Сценарій перевіряє лише клас «недозволений перехід»; інші класи помилок —
модульними тестами за AC-NF-006.

³ CLI (зокрема нагадування REQ-F-016 і довідка) не входить в обсяг ЛР №5 за рішенням людини; тікети залишаються відкритими.

⁴ Не перевірено в ЛР №5: AC-NF-001 сформульовано для команд CLI; запуск на Linux потребує CI (див. [logs/verification.md](../logs/verification.md), розділ 4).

Вимоги без BDD-сценарію перевіряються безпосередньо за критерієм прийняття
(модульні/інтеграційні тести).
