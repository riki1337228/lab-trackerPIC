# Lab Tracker

Lab Tracker - локальна система, в якій студент веде облік своїх лабораторних робіт: дисципліни, роботи з дедлайнами, стани від «Не розпочата» до «Захищена», бали, прострочення та історія станів. Доступ - через REST API на `127.0.0.1`. Дані зберігаються у файлі JSON на комп'ютері користувача.

Проєкт зроблено в практикумі з Specification-Driven Development (SDD): спершу задум і специфікація (`spec/`), потім план, контракт API, тести й код. Документацію для користувача описано в [docs/user-guide.md](docs/user-guide.md).

## Вимоги

| Що | Версія | Для чого |
|---|---|---|
| Python | ≥ 3.11 (перевірено на 3.13, Windows 11) | програма; для роботи потрібна лише стандартна бібліотека |
| Залежності з `requirements-dev.txt` | закріплені версії | лише тести, лінтер і збирання документації |
| Node.js із `npx` | ≥ 18 | необов'язково: live-перевірка контракту (Prism) і генерація HTML-довідника REST API (Redocly) |

## Встановлення

Windows (PowerShell):

```powershell
git clone https://github.com/riki1337228/lab-trackerPIC.git lab-tracker
cd lab-tracker
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Linux / macOS (bash; на цих системах проєкт не перевірявся):

```bash
git clone https://github.com/riki1337228/lab-trackerPIC.git lab-tracker
cd lab-tracker
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
```

Щоб лише запустити програму, `pip install` не потрібен: досить Python.

## Запуск

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m labtracker.api
```

У bash: `PYTHONPATH=src .venv/bin/python -m labtracker.api`.

Після запуску сервер друкує адресу і шлях до журналу:

```
Lab Tracker API: http://127.0.0.1:8765  (журнал: C:\Users\<ім'я>\.labtracker\labtracker.log)
```

Сервер приймає з'єднання лише з цього комп'ютера (127.0.0.1). Зупинка - `Ctrl+C`.

Перевірити, що сервер працює, можна в іншому вікні:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/overview
```

Або відкрити `http://127.0.0.1:8765/overview` у браузері. Основні сценарії роботи описано в [docs/user-guide.md](docs/user-guide.md).

**Не запускайте другий сервер на тому самому порту.** На Windows другий екземпляр стартує без помилки і друкує адресу, але запити й далі обслуговує перший. Щоб запустити ще один сервер, задайте інший порт через `LABTRACKER_PORT`.

## Налаштування

Усі налаштування задаються змінними середовища. Якщо змінну не задано, діє типове значення.

| Змінна | Типове значення | Призначення |
|---|---|---|
| `LABTRACKER_DATA` | `~/.labtracker/data.json` | файл даних; створюється під час першої зміни даних |
| `LABTRACKER_LOG` | `~/.labtracker/labtracker.log` | журнал дій у форматі JSON Lines |
| `LABTRACKER_PORT` | `8765` | порт API (адреса завжди `127.0.0.1`) |
| `LABTRACKER_TODAY` | системна дата | «сьогоднішня» дата `РРРР-ММ-ДД` для перевірки прострочень; некоректне значення не дає запустити сервер |

Приклад: окремий файл даних для експериментів.

```powershell
$env:LABTRACKER_DATA = "$env:TEMP\lt-demo\data.json"
$env:LABTRACKER_LOG  = "$env:TEMP\lt-demo\labtracker.log"
```

Звіт по журналу дій: `.\.venv\Scripts\python.exe -m labtracker.logreport [файл журналу]`. Без аргументу звіт будується по файлу з `LABTRACKER_LOG` або по типовому.

## Тести й перевірки

Команди запускаються з кореня репозиторію в активованому або явно вказаному `.venv`. Тести не чіпають реальний `~/.labtracker`: кожен працює з тимчасовою текою.

| Перевірка | Команда | Очікуваний результат |
|---|---|---|
| Модульні й API-тести (130) | `.\.venv\Scripts\python.exe -m unittest discover -s tests -t .` | `Ran 130 tests ... OK` |
| Стиль коду (`docs/coding-convention.md`) | `.\.venv\Scripts\ruff.exe check src tests` і `.\.venv\Scripts\ruff.exe format --check src tests` | `All checks passed!`, `33 files already formatted` |
| Термінологія проти глосарію | `.\.venv\Scripts\python.exe tests/contract/glossary_check.py` | рядок `Синоніми замість термінів глосарію:`, під ним `немає` |
| Документація API проти коду | `.\.venv\Scripts\python.exe tests/contract/docs_check.py` | `Розбіжності документації з кодом: немає` |
| Посібник користувача на справжньому сервері (Windows) | `.\.venv\Scripts\python.exe tests/contract/user_guide_check.py` | `Очікуваних рядків виводу: 64, знайдено: 64` |
| Справжній сервер проти контракту (Node.js) | `.\.venv\Scripts\python.exe tests/contract/live_contract_check.py` | `31/31 PASS; порушень контракту у відповідях сервера: немає` |

Якщо в консолі Windows замість українських літер видно «кракозябри», перед запуском виконайте `$env:PYTHONIOENCODING = "utf-8"`.

## Документація

| Документ | Зміст |
|---|---|
| [docs/user-guide.md](docs/user-guide.md) | Посібник користувача: основні сценарії й помилки |
| [docs/architecture.md](docs/architecture.md) | Компоненти системи та їхні залежності |
| [spec/api/openapi.yaml](spec/api/openapi.yaml) | Контракт REST API (OpenAPI 3.0.3), першоджерело для API |
| [docs/reference/rest-api.html](docs/reference/rest-api.html) | HTML-довідник REST API, згенерований з контракту |
| `docs/sphinx/` | Довідник Python API з docstring-ів, збирається Sphinx (команда нижче) |
| [docs/coding-convention.md](docs/coding-convention.md) | Конвенція коду |
| [spec/srs.tex](spec/srs.tex), [spec/addenda/](spec/addenda/) | Вимоги (SRS) і адендуми ADD-001…ADD-004 |
| [spec/traceability.md](spec/traceability.md) | Матриця простежуваності: вимога, тест, код, документація |

Збирання довідника Python API (результат - `docs/sphinx/_build/html/index.html`):

```powershell
.\.venv\Scripts\python.exe -m sphinx -W -b html docs/sphinx docs/sphinx/_build/html
```

Перегенерація HTML-довідника REST API після зміни контракту (потрібен Node.js):

```powershell
npx --yes @redocly/cli@1.34.3 build-docs spec/api/openapi.yaml -o docs/reference/rest-api.html
```

## Структура репозиторію

| Каталог | Вміст |
|---|---|
| `spec/` | Задум, SRS, адендуми, BDD-сценарії, контракт API, матриця простежуваності |
| `src/labtracker/` | Програмний код (лише стандартна бібліотека Python) |
| `tests/` | Модульні (`unit`), API- (`api`) та контрактні (`contract`) перевірки |
| `docs/` | Документація продукту й процесу (архітектура, посібник, конвенції, план) |
| `logs/` | Журнали взаємодії з кодинговим агентом і рішення контрольних точок (гейтів) |

Правила роботи з Git: [docs/git-workflow.md](docs/git-workflow.md).
