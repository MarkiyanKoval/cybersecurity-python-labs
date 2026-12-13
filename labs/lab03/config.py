"""Параметри варіанта 14: реєстр ризиків контейнерної конфігурації."""

VARIANT = 14
SUBJECT = "Реєстр ризиків контейнерної конфігурації"
DESCRIPTION = (
    "Сервіс обліку результатів перевірки конфігурації контейнерного "
    "середовища. Категорія визначає напрям перевірки (image, runtime, "
    "secrets), value — навчальну оцінку ризику знахідки від 0 до 10 "
    "(одиниця: score), status — стан опрацювання (new, in_progress, done). "
    "Знахідки з оцінкою не нижче порога 6.0 потребують першочергового "
    "опрацювання."
)
UNIT = "score"
THRESHOLD = 6.0
VALUE_MIN = 0.0
VALUE_MAX = 10.0
CATEGORIES = ("image", "runtime", "secrets")
RECORD_TITLE = "Знахідка контейнерного аудиту"
STATUSES = ("new", "in_progress", "done")
BULK_MIN_ITEMS = 1
BULK_MAX_ITEMS = 100
LIST_DEFAULT_LIMIT = 20
LIST_MAX_LIMIT = 100
