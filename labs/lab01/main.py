"""Лабораторна робота №1: демонстрація роботи всіх трьох завдань."""

import os
import sys

sys.path.append(
    os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
)

from labs.lab01.task1 import run_task1  # noqa: E402
from labs.lab01.task2 import run_task2  # noqa: E402
from labs.lab01.task3 import run_task3  # noqa: E402
from shared.student import (  # noqa: E402
    GROUP_NAME,
    STUDENT_NAME,
    VARIANT_NUMBER,
)


def print_title(title):
    """Виводить заголовок розділу."""
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def main():
    """Головна функція: послідовно запускає завдання 1-3."""
    print(f"ЛР №1 | {STUDENT_NAME} | {GROUP_NAME} | Варіант {VARIANT_NUMBER}")
    print_title("Завдання 1. Аналізатор надійності паролів")
    run_task1()
    print_title("Завдання 2. Система контролю доступу")
    run_task2()
    print_title("Завдання 3. Хешування, CSV-база та JSON-логування")
    run_task3()


if __name__ == "__main__":
    main()
