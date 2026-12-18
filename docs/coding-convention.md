# Coding Convention Lab Tracker (ЛР № 6)

**Рішення людини (2026-12-18):** основа - PEP 8 і PEP 257 з довжиною рядка 100; docstring-и в Google-стилі українською; перевірка й форматування - ruff 0.8.4 (налаштування в `pyproject.toml`).

## 1. Основа

| Що | Правило | Чим перевіряється |
|---|---|---|
| Оформлення | PEP 8; довжина рядка - до 100 символів (PEP 8 допускає до 99 для команди, що домовилася про це; українські повідомлення при 79 довелося б різати дуже дрібно) | `ruff check` (E, W), `ruff format` |
| Форматування | Стиль `ruff format` (сумісний з Black): подвійні лапки, кома в кінці багаторядкових переліків | `ruff format --check` |
| Імпорти | Стандартна бібліотека → сторонні → пакет `labtracker`; по одному модулю в рядку | `ruff check` (I) |
| Помилки й застарілі конструкції | pyflakes, bugbear, pyupgrade для Python ≥ 3.11 | `ruff check` (F, B, UP) |
| Імена | PEP 8: `snake_case` для функцій і змінних, `PascalCase` для класів, `UPPER_CASE` для констант, `_` на початку для внутрішніх елементів | `ruff check` (N) |
| Docstring-и | PEP 257, Google-стиль, українською | `ruff check` (D, convention = google) |

## 2. Термінологія предметної області

Ідентифікатори в коді, полях JSON і шляхах API використовують **коди глосарію SRS** без синонімів: `discipline`, `lab`, `number`, `deadline`, `today`, `status`, `not_started`, `in_progress`, `submitted`, `returned`, `defended`, `previous_status`, `undo`, `max_score`, `score`, `overdue`. Терміни адендумів: `history`, `StatusChange`, `kind` (`transition` / `undo`) - ADD-004; події журналу - ADD-002. Заборонені синоніми з глосарію (наприклад, «graded» чи «оцінена» замість `defended`) не використовуються.

## 3. Docstring-и

- Обов'язкові для модулів, публічних класів, публічних функцій і методів пакета `labtracker`.
- Перший рядок - що робить елемент і навіщо (з посиланням на вимогу, якщо доречно). Розділи `Args:`, `Returns:`, `Raises:` - лише коли вони несуть інформацію, якої не видно із сигнатури: допустимі значення, одиниці, коди помилок `DomainError`, побічні ефекти (запис у файл, журнал).
- Docstring не переказує очевидний код. Коментар у тілі пояснює «чому», а не «що».

```python
def change_status(self, discipline: str, number: int, status, score=None) -> dict:
    """Перевести роботу в інший стан за таблицею переходів (REQ-F-009...F-011).

    Args:
        status: Код цільового стану з глосарію.
        score: Отримані бали; обов'язкові лише для ``defended``.

    Returns:
        Подання роботи для API (ADD-001 § 4).

    Raises:
        DomainError: ``missing_field``, ``invalid_value``, ``not_found``,
            ``transition_not_allowed``, ``max_score_required``, ``score_out_of_range``.
    """
```

## 4. Обґрунтовані винятки

| Правило | Де | Чому |
|---|---|---|
| N802 (ім'я функції не в нижньому регістрі) | `api/server.py`: `do_GET`, `do_POST`, `do_PATCH`, `do_DELETE` | Імена задає стандартний `http.server.BaseHTTPRequestHandler` |
| N802 | `tests/support.py`: `assertDomainError` | Допоміжна перевірка повторює стиль методів `unittest.TestCase.assert*` |
| D (docstring-и) | `tests/` | Назва тестового методу й коментар з AC/SC-ID описують перевірку; docstring-и в тестах були б повтором |

## 5. Перевірка

```
.venv\Scripts\ruff check src tests
.venv\Scripts\ruff format --check src tests
```
Автоматичне переформатування допускається лише разом із повним прогоном тестів і перевіркою контракту (поведінка не змінюється).
