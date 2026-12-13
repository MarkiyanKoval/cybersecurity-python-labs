"""Завдання 1: комплексний аналізатор надійності паролів (варіант 14)."""

import os
import random
import string
import sys

sys.path.append(
    os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
)

from shared.student import STUDENT_NAME, VARIANT_NUMBER  # noqa: E402

PASSWORDS = [
    "C2@Command",
    "plain123",
    "Backdoor@D3tect",
    "public123",
    "Rootk1t@Hunt",
    "access123",
    "Exploit@An4lysis",
    "basic",
    "Payload@D3code",
    "default123",
]
CRITERIA = {
    "min_length": 10,
    "require_digits": True,
    "require_upper": True,
    "require_special": True,
}
FORBIDDEN_PASSWORDS = {
    "plain123",
    "public123",
    "access123",
    "basic",
    "default123",
    "user",
}

FORBIDDEN = "Заборонений"
WEAK = "Слабкий"
MEDIUM = "Середній"
STRONG = "Сильний"
VERY_STRONG = "Дуже сильний"


def add_duplicates(passwords, count=3):
    """Повертає копію списку з дублікатами випадкових паролів у кінці."""
    result = list(passwords)
    indexes = [random.randrange(len(passwords)) for _ in range(count)]
    for index in indexes:
        result.append(passwords[index])
    return result, indexes


def get_char_groups(password):
    """Визначає, які групи символів містить пароль."""
    return {
        "digit": any(ch.isdigit() for ch in password),
        "upper": any(ch.isupper() for ch in password),
        "lower": any(ch.islower() for ch in password),
        "special": any(ch in string.punctuation for ch in password),
    }


def meets_all_criteria(groups, criteria):
    """Перевіряє, чи виконано всі обов'язкові критерії з варіанту."""
    checks = []
    if criteria.get("require_digits"):
        checks.append(groups["digit"])
    if criteria.get("require_upper"):
        checks.append(groups["upper"])
    if criteria.get("require_special"):
        checks.append(groups["special"])
    return all(checks)


def evaluate_password(password, all_passwords, criteria, forbidden):
    """Оцінює надійність одного пароля та повертає категорію."""
    min_length = criteria["min_length"]
    if password.lower() in forbidden or len(password) < min_length:
        return FORBIDDEN

    groups = get_char_groups(password)
    groups_count = sum(groups.values())

    if meets_all_criteria(groups, criteria):
        is_unique = all_passwords.count(password) == 1
        if len(password) >= min_length + 4 and is_unique:
            return VERY_STRONG
        return STRONG
    if groups_count >= 2:
        return MEDIUM
    return WEAK


def print_table(rows):
    """Виводить результати аналізу у вигляді таблиці."""
    header = f"{'№':>3} | {'Пароль':<18} | {'Довж.':>5} | {'Повт.':>5} | "
    header += "Оцінка"
    print(header)
    print("-" * len(header) + "-" * 8)
    for number, (password, length, repeats, level) in enumerate(rows, 1):
        print(
            f"{number:>3} | {password:<18} | {length:>5} | "
            f"{repeats:>5} | {level}"
        )


def run_task1():
    """Запускає аналіз паролів та виводить результат."""
    print(f"Студент: {STUDENT_NAME}, варіант {VARIANT_NUMBER}")
    print(f"Критерії: {CRITERIA}\n")

    passwords, indexes = add_duplicates(PASSWORDS)
    print(f"Випадкові індекси для дублікатів: {indexes}")
    print(f"Додано дублікати: {[PASSWORDS[i] for i in indexes]}\n")

    rows = []
    for password in passwords:
        level = evaluate_password(
            password, passwords, CRITERIA, FORBIDDEN_PASSWORDS
        )
        rows.append(
            (password, len(password), passwords.count(password), level)
        )
    print_table(rows)

    summary = {}
    for *_, level in rows:
        summary[level] = summary.get(level, 0) + 1
    print("\nПідсумок:")
    for level, count in summary.items():
        print(f"  {level}: {count}")


if __name__ == "__main__":
    run_task1()
