# Інструкція для валідації (ЛР № 5, крок 7)

Мета валідації - людина сама перевіряє, що система розв'язує початкову потребу (облік лабораторних робіт студентом) і що адендум ADD-004 (історія станів) справді корисний. Дані беруться з тимчасової теки, тож реальний `~/.labtracker` не зачіпається.

## 1. Запуск сервера (вікно PowerShell №1)

```powershell
cd C:\Users\Rodion\Desktop\lab-tracker
$env:PYTHONPATH = "src"
$env:LABTRACKER_DATA = "$env:TEMP\lt-validation\data.json"
$env:LABTRACKER_LOG  = "$env:TEMP\lt-validation\labtracker.log"
.\.venv\Scripts\python.exe -m labtracker.api
```
Сервер слухає `http://127.0.0.1:8765`. Зупинка - `Ctrl+C`.

## 2. Сценарії (вікно PowerShell №2)

```powershell
$Base = "http://127.0.0.1:8765"
function Send-Api($Method, $Path, $Body) { $r = @{ Method = $Method; Uri = "$Base$Path"; ContentType = "application/json; charset=utf-8" }; if ($Body) { $r.Body = [Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json -Compress)) }; Invoke-RestMethod @r }
$D = "/disciplines/" + [uri]::EscapeDataString("ООП")
```

| № | Що робимо | Команда | Чого очікуємо |
|---|---|---|---|
| 1 | Додати дисципліну | `Send-Api POST /disciplines @{name="ООП"}` | `name: ООП, lab_count: 0` |
| 2 | Додати роботу | `Send-Api POST "$D/labs" @{number=1; title="Класи"; deadline="2026-12-25"; max_score=10}` | стан `not_started` |
| 3 | Почати й здати | `Send-Api POST "$D/labs/1/transitions" @{status="in_progress"}`, потім `@{status="submitted"}` | стан змінюється |
| 4 | Недозволений перехід | `Send-Api POST "$D/labs/1/transitions" @{status="not_started"}` | червоний текст помилки (так PowerShell показує 409) з кодом `transition_not_allowed` і поясненням українською, які переходи дозволені |
| 5 | Захистити з балами | `Send-Api POST "$D/labs/1/transitions" @{status="defended"; score=8}` | `score: 8` |
| 6 | Огляд і підсумок | `Send-Api GET /overview`, `Send-Api GET "$D/summary"` | захищена 1 з 1, бали 8 з 10 |
| 7 | **Історія (ADD-004)** | `Send-Api GET "$D/labs/1/history" \| Format-Table` | 3 записи: `not_started→in_progress`, `in_progress→submitted`, `submitted→defended (8)` |
| 8 | Скасувати захист і знову історія | `Send-Api POST "$D/labs/1/undo"`, потім команда з кроку 7 | додано запис `undo: defended→submitted` |
| 9 | Перезапустити сервер (Ctrl+C і знову крок 1) і повторити крок 7 | | історія збереглася |
| 10 | Журнал дій | `.\.venv\Scripts\python.exe -m labtracker.logreport "$env:TEMP\lt-validation\labtracker.log"` | події, коди відповідей, ERROR немає |

GET-запити можна відкривати й у браузері, наприклад `http://127.0.0.1:8765/overview`.

## 3. Питання до людини

1. Чи покривають основні сценарії (дисципліни, роботи, стани, огляд, підсумок) потребу, з якої починався проєкт?
2. Чи корисна історія станів (ADD-004), тобто чи було варто розширювати межі версії 1.0?
3. Чи є щось незручне або очікуване, але відсутнє?
