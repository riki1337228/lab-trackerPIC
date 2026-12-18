"""Помилки предметної області з кодами єдиної моделі помилок.

Коди збігаються зі схемою Error контракту spec/api/openapi.yaml.
"""

CODES = (
    "invalid_value",
    "missing_field",
    "not_found",
    "already_exists",
    "confirmation_required",
    "transition_not_allowed",
    "max_score_required",
    "score_out_of_range",
    "max_score_below_score",
    "undo_unavailable",
    "data_file_invalid",
    "internal_error",  # ADD-003: непередбачена помилка сервера (500), подробиці лише в журналі
)


class DomainError(Exception):
    """Порушення правила предметної області.

    Шар API перетворює код на статус HTTP і віддає тіло {code, message, details}.
    """

    def __init__(
        self, code: str, message: str, details: dict | None = None, internal: dict | None = None
    ):
        """Створити помилку.

        Args:
            code: один із CODES.
            message: пояснення для користувача українською.
            details: машинно-читані подробиці (поле, допустимі значення тощо).
            internal: службова інформація лише для журналу (наприклад, шлях до файлу);
                назовні не передається.

        Raises:
            ValueError: невідомий код - помилка програміста, а не користувача.
        """
        if code not in CODES:
            raise ValueError(f"невідомий код помилки: {code}")
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}
        self.internal = internal or {}
