"""Налаштування варіанта 14 для ЛР №5."""

from dataclasses import dataclass


@dataclass(frozen=True)
class VariantSettings:
    """Предметна сфера, зміст x та y і поріг T."""

    number: int
    domain: str
    unit_of_observation: str
    x_label: str
    y_label: str
    threshold: float


VARIANTS: dict[int, VariantSettings] = {
    14: VariantSettings(
        number=14,
        domain="Обслуговування",
        unit_of_observation="погодинне спостереження центру",
        x_label="Кількість відвідувачів",
        y_label="Середній час очікування, хв",
        threshold=30,
    ),
}
