# Посібник користувача Lab Tracker

Посібник описує, як студент веде облік лабораторних робіт через локальний REST API: дисципліни, роботи, стани, скасування, огляд, підсумок та історія станів. Терміни взято з глосарію SRS (`spec/srs.tex`, розділ «Глосарій»); у дужках подано коди, якими ці терміни називаються в API. Встановлення і запуск описано в [README.md](../README.md). Повний опис операцій містить [довідник REST API](reference/rest-api.html).

Приклади нижче виконано в Windows PowerShell 5.1 на чистому файлі даних із «сьогодні» = 2026-12-18. Відповіді наведено так, як їх друкує PowerShell.

## 1. Підготовка

**Вікно 1 - сервер.** У прикладах використано окремий файл даних, тому реальний `~/.labtracker` не зачіпається. Щоб вести справжній облік, пропустіть рядки з `LABTRACKER_DATA`, `LABTRACKER_LOG` і `LABTRACKER_TODAY`.

```powershell
cd lab-tracker
$env:PYTHONPATH = "src"
$env:LABTRACKER_DATA  = "$env:TEMP\lt-guide\data.json"
$env:LABTRACKER_LOG   = "$env:TEMP\lt-guide\labtracker.log"
$env:LABTRACKER_TODAY = "2026-12-18"
.\.venv\Scripts\python.exe -m labtracker.api
```

**Вікно 2 - запити.** Помічник `Send-Api` надсилає запит із тілом JSON в UTF-8. Успішну відповідь він повертає як об'єкт; для відмови друкує код HTTP і тіло помилки. Функція `D` будує шлях до дисципліни, бо назву з кирилицею чи пробілами в адресі треба кодувати.

```powershell
$Base = "http://127.0.0.1:8765"
function Send-Api($Method, $Path, $Body) {
  $r = @{ Method = $Method; Uri = "$Base$Path"; ContentType = "application/json; charset=utf-8" }
  if ($Body) { $r.Body = [Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json -Compress)) }
  try { Invoke-RestMethod @r }
  catch {
    if (-not $_.Exception.Response) { throw }
    Write-Host "HTTP $([int]$_.Exception.Response.StatusCode) $($_.ErrorDetails.Message)" -ForegroundColor Yellow
  }
}
function D($Name) { "/disciplines/" + [uri]::EscapeDataString($Name) }
```

GET-запити можна відкривати й у браузері, наприклад `http://127.0.0.1:8765/overview`. Підійде будь-який HTTP-клієнт (curl, Postman): операції однакові.

## 2. Дисципліни (`discipline`)

Дисципліна ідентифікується назвою. Великі й малі літери при цьому не розрізняються: «ООП» і «ооп» - одна дисципліна. Назва має від 1 до 100 символів; крайні пробіли обрізаються.

| Дія | Запит |
|---|---|
| Додати | `Send-Api POST /disciplines @{name="ООП"}` |
| Список (за українською абеткою) | `Send-Api GET /disciplines` |
| Перейменувати (роботи зберігаються) | `Send-Api PATCH (D "Бази даних") @{name="Бази даних і SQL"}` |
| Видалити | `Send-Api DELETE (D "ООП")` |

```powershell
Send-Api POST /disciplines @{name="Бази даних"}
Send-Api POST /disciplines @{name="ООП"}
Send-Api POST /disciplines @{name="ооп"}
Send-Api GET /disciplines
Send-Api PATCH (D "Бази даних") @{name="Бази даних і SQL"}
```

Третій запит відхилено, бо «ооп» і «ООП» - одна назва. Список і перейменування:

```
HTTP 409 {"code": "already_exists", "message": "Дисципліна «ООП» вже існує.", "details": {"field": "name", "value": "ооп"}}

name       lab_count
----       ---------
Бази даних         0
ООП                0

name             lab_count
----             ---------
Бази даних і SQL         0
```

Якщо в дисципліні є роботи, її видалення треба підтвердити параметром `confirm=true`. Інакше система відповідає кодом `confirmation_required` і повідомляє, скільки робіт буде видалено (приклад - у розділі 9).

## 3. Роботи (`lab`)

Робота належить одній дисципліні й визначається номером (`number`, ціле ≥ 1, унікальний у дисципліні). Обов'язкові поля - `number` і `title` (1…200 символів). Необов'язкові поля:

- `deadline` - дедлайн, дата `РРРР-ММ-ДД`, до якої роботу треба здати включно;
- `max_score` - максимальний бал, ціле ≥ 1;
- `link` - посилання;
- `notes` - нотатки.

Нова робота завжди має стан «Не розпочата» (`not_started`). Стан і бали через створення чи редагування не змінюються, лише переходами (розділ 4).

```powershell
$OOP = D "ООП"; $DB = D "Бази даних і SQL"
Send-Api POST "$OOP/labs" @{number=1; title="Класи та об'єкти"; deadline="2026-12-15"}
Send-Api POST "$OOP/labs" @{number=2; title="Спадкування"; deadline="2026-12-22"; max_score=10}
Send-Api POST "$DB/labs" @{number=1; title="Нормалізація"; deadline="2026-12-20"; max_score=5}
Send-Api GET /labs | Format-Table discipline, number, title, deadline, status, overdue
```

```
discipline       number title            deadline   status      overdue
----------       ------ -----            --------   ------      -------
Бази даних і SQL      1 Нормалізація     2026-12-20 not_started   False
ООП                   1 Класи та об'єкти 2026-12-15 not_started    True
ООП                   2 Спадкування      2026-12-22 not_started   False
```

| Дія | Запит |
|---|---|
| Список усіх робіт (дисципліни за абеткою, роботи за номером) | `Send-Api GET /labs` |
| Роботи однієї дисципліни | `Send-Api GET "$OOP/labs"` або `Send-Api GET "/labs?discipline=ООП"` |
| Картка роботи (усі атрибути) | `Send-Api GET "$OOP/labs/1"` |
| Змінити атрибути (лише передані поля; `$null` очищує необов'язкове поле) | `Send-Api PATCH "$OOP/labs/1" @{link="https://example.edu/oop/lab1"; notes="Варіант 7"}` |
| Видалити роботу разом з її історією | `Send-Api DELETE "$DB/labs/1"` |

Картка роботи:

```
discipline      : ООП
number          : 1
title           : Класи та об'єкти
deadline        : 2026-12-15
link            :
notes           :
max_score       :
score           :
status          : not_started
previous_status :
overdue         : True
```

Порожнє значення в API - `null`; PowerShell показує його як порожнє місце.

## 4. Стани роботи (`status`) і переходи

API приймає й повертає коди станів. Назви для показу:

| Код | Назва | Значення |
|---|---|---|
| `not_started` | Не розпочата | роботу додано, виконання не почалося (початковий стан) |
| `in_progress` | Виконується | студент працює над роботою |
| `submitted` | Здана | звіт надіслано викладачу, рішення про захист ще немає |
| `returned` | Повернута на доопрацювання | викладач не прийняв здану роботу |
| `defended` | Захищена | роботу прийнято, виставлено бали (кінцевий стан) |

«Здана» означає лише передачу звіту, а не захист.

Дозволені переходи:

| Із | У |
|---|---|
| Не розпочата | Виконується, Здана, Захищена |
| Виконується | Здана, Захищена |
| Здана | Повернута на доопрацювання, Захищена |
| Повернута на доопрацювання | Здана, Захищена |
| Захищена | - (можливе лише скасування) |

Етапи можна пропускати: наприклад, одразу з «Не розпочата» в «Захищена». У стан «Повернута на доопрацювання» можна потрапити лише зі стану «Здана». Перехід виконує запит `POST …/transitions` з тілом `{status}`:

```powershell
Send-Api POST "$OOP/labs/2/transitions" @{status="in_progress"}
Send-Api POST "$OOP/labs/2/transitions" @{status="submitted"}
Send-Api POST "$OOP/labs/2/transitions" @{status="returned"}
Send-Api POST "$OOP/labs/2/transitions" @{status="in_progress"}
```

Останній перехід не дозволено. Система пояснює, які переходи можливі:

```
HTTP 409 {"code": "transition_not_allowed", "message": "Перехід «Повернута на доопрацювання» → «Виконується» не дозволено. Дозволені переходи — submitted, defended.", "details": {"current_status": "returned", "allowed": ["submitted", "defended"]}}
```

**Захист з балами.** Для переходу в «Захищена» потрібні отримані бали (`score`) від 0 до максимального балу. Максимальний бал роботи має бути задано заздалегідь.

```powershell
Send-Api POST "$OOP/labs/2/transitions" @{status="submitted"}
Send-Api POST "$OOP/labs/2/transitions" @{status="defended"; score=12}
Send-Api POST "$OOP/labs/2/transitions" @{status="defended"; score=9} | Format-List status, previous_status, score, max_score
Send-Api POST "$OOP/labs/1/transitions" @{status="defended"; score=5}
```

```
HTTP 409 {"code": "score_out_of_range", "message": "Бали 12 перевищують максимальний бал 10.", "details": {"field": "score", "max_score": 10}}

status          : defended
previous_status : submitted
score           : 9
max_score       : 10

HTTP 409 {"code": "max_score_required", "message": "Спочатку задайте максимальний бал роботи (поле max_score).", "details": {"field": "max_score"}}
```

## 5. Скасування переходу (`undo`)

Скасування повертає роботу в попередній стан (`previous_status`) і очищує бали. Глибина - один крок: після скасування повторно скасувати не можна, доки не буде нового переходу.

```powershell
Send-Api POST "$OOP/labs/2/undo" | Format-List status, previous_status, score
Send-Api POST "$OOP/labs/2/undo"
Send-Api POST "$OOP/labs/2/transitions" @{status="defended"; score=9}
```

```
status          : submitted
previous_status :
score           :

HTTP 409 {"code": "undo_unavailable", "message": "Немає переходу, який можна скасувати.", "details": {"current_status": "submitted"}}
```

## 6. Огляд: прострочені, повернуті, найближчі

`GET /overview` збирає на сьогодні (`today`) три списки:

- **прострочені** (`overdue`) - дедлайн раніше за сьогодні, стан «Не розпочата» або «Виконується». Прострочення - обчислювана ознака, а не стан; повернута робота простроченою не вважається;
- **повернуті** (`returned`) - роботи в стані «Повернута на доопрацювання»;
- **найближчі** (`upcoming`) - стан «Не розпочата», «Виконується» або «Здана», дедлайн від сьогодні до сьогодні + 7 днів включно.

Кожен список упорядковано за дедлайном. Роботи без дедлайну стоять у кінці.

```powershell
$o = Send-Api GET /overview
$o.today
$o.overdue  | Format-Table discipline, number, title, deadline, status
$o.returned | Format-Table discipline, number, title, deadline, status
$o.upcoming | Format-Table discipline, number, title, deadline, status
```

```
2026-12-18

discipline number title            deadline   status
---------- ------ -----            --------   ------
ООП             1 Класи та об'єкти 2026-12-15 not_started

discipline       number title        deadline   status
----------       ------ -----        --------   ------
Бази даних і SQL      1 Нормалізація 2026-12-20 not_started
```

Тут список повернутих робіт порожній, тому PowerShell нічого не друкує між простроченими й найближчими. Робота ООП №2 у найближчі не потрапила, бо вона вже захищена.

## 7. Підсумок дисципліни

Підсумок показує кількість захищених робіт від загальної кількості, а також суму отриманих балів і суму максимальних балів **захищених** робіт.

```powershell
Send-Api GET /summary | Format-Table
Send-Api GET "$OOP/summary"
```

```
discipline       defended total score_sum max_score_sum
----------       -------- ----- --------- -------------
Бази даних і SQL        0     1         0             0
ООП                     1     2         9            10

discipline    : ООП
defended      : 1
total         : 2
score_sum     : 9
max_score_sum : 10
```

Без `| Format-Table` PowerShell показує об'єкти з п'ятьма й більше полями списком, як у другій відповіді.

## 8. Історія станів (ADD-004)

Кожен успішний перехід і кожне скасування записуються в історію роботи: дата (`at`), вид (`kind`: `transition` - перехід, `undo` - скасування), стан до (`from`) і після (`to`), бали. Відхилені спроби в історію не потрапляють. Історія зберігається у файлі даних, переживає перезапуск сервера і видаляється разом із роботою.

```powershell
Send-Api GET "$OOP/labs/2/history" | Format-Table
```

```
at         kind       from        to          score
--         ----       ----        --          -----
2026-12-18 transition not_started in_progress
2026-12-18 transition in_progress submitted
2026-12-18 transition submitted   returned
2026-12-18 transition returned    submitted
2026-12-18 transition submitted   defended    9
2026-12-18 undo       defended    submitted
2026-12-18 transition submitted   defended    9
```

## 9. Видалення

```powershell
Send-Api DELETE "$DB/labs/1"
Send-Api DELETE $OOP
Send-Api DELETE "$($OOP)?confirm=true"
Send-Api GET /disciplines
```

```
HTTP 409 {"code": "confirmation_required", "message": "Дисципліна «ООП» містить робіт: 2. Щоб видалити її разом із роботами, повторіть запит з confirm=true.", "details": {"lab_count": 2}}

name             lab_count
----             ---------
Бази даних і SQL         0
```

Успішне видалення нічого не друкує (відповідь 204 без тіла). Видалення не скасовується.

## 10. Помилки

Кожна відмова має код HTTP і тіло `{code, message, details}`. `message` пояснює українською, що не так, а `details` містить машинно-читані подробиці. Відхилена дія дані не змінює.

| Код | HTTP | Коли виникає | Що зробити |
|---|---|---|---|
| `invalid_value` | 400 | неправильний формат поля: дата не `РРРР-ММ-ДД`, номер не ціле ≥ 1, невідомий стан, зайве поле (наприклад, `status` у тілі створення роботи) | виправити поле, назване в `details.field` |
| `missing_field` | 400 | не вказано обов'язкове поле (`name`, `number`, `title`, `status`; `score` для захисту) | додати поле |
| `not_found` | 404 | немає дисципліни, роботи або ресурсу | перевірити назву дисципліни і номер роботи |
| `already_exists` | 409 | назва дисципліни або номер роботи вже зайняті | обрати іншу назву чи номер |
| `confirmation_required` | 409 | видалення дисципліни з роботами без `confirm=true` | повторити з `?confirm=true`, якщо роботи справді треба видалити |
| `transition_not_allowed` | 409 | перехід не дозволено діаграмою станів | обрати один зі станів у `details.allowed` |
| `max_score_required` | 409 | захист роботи без максимального балу | задати `max_score` через редагування роботи |
| `score_out_of_range` | 409 | бали більші за максимальний бал | перевірити бали |
| `max_score_below_score` | 409 | у захищеної роботи максимальний бал зменшують нижче за отримані бали | залишити максимальний бал не меншим за бали |
| `undo_unavailable` | 409 | немає переходу, який можна скасувати | - |
| `data_file_invalid` | 500 | файл даних пошкоджено або має невідомий формат | відновити файл із резервної копії; система його не змінює |
| `internal_error` | 500 | непередбачена помилка сервера | подробиці - у журналі дій |

## 11. Дані та журнал

- **Файл даних** - один JSON-файл (за замовчуванням `~/.labtracker/data.json`, змінна `LABTRACKER_DATA`). Файл створюється під час першої зміни даних і записується атомарно. Резервна копія - звичайна копія цього файлу при зупиненому сервері.
- **Журнал дій** - `~/.labtracker/labtracker.log` (змінна `LABTRACKER_LOG`), по одному JSON-рядку на подію: запити, зміни даних, відмови, помилки. Нотатки й посилання в журнал не записуються. Короткий звіт: `.\.venv\Scripts\python.exe -m labtracker.logreport`.

## 12. Чого немає в API

За ADD-001 у системи два рівноправні інтерфейси до одного ядра: командний рядок (CLI) і REST API. Щоденне нагадування про прострочені, повернуті й термінові роботи (REQ-F-016) - функція лише CLI, через API воно не надається. Сам CLI за рішенням людини не ввійшов в обсяг реалізації ЛР № 5 (`spec/traceability.md`, примітка ³), тому зараз система доступна лише через API. В API стани передаються кодами, а відсутні значення - `null` (ADD-001 §4); назви станів дає таблиця з розділу 4.
