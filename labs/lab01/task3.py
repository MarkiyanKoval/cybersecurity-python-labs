"""Завдання 3: хешування, CSV-база та JSON-логування (варіант 14).

Алгоритм хешування: sha512, мінімальна довжина пароля: 16.
"""

import csv
import functools
import hashlib
import json
import os
import sys
from datetime import datetime

sys.path.append(
    os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
)

from shared.student import VARIANT_NUMBER  # noqa: E402

HASH_ALGORITHM = "sha512"
MIN_PASSWORD_LENGTH = 16

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
USERS_FILE = os.path.join(DATA_DIR, "users.csv")
LOG_FILE = os.path.join(DATA_DIR, "log.json")

# Персональна сіль: номер варіанту, доповнений зліва нулями до 5 символів
SALT = str(VARIANT_NUMBER).zfill(5)

users_to_register = (
    ("blockchain_dev", "Bl0ckch@in_Dev_2025"),
    ("contract_auditor", "Sm@rtC0ntract_Audit!"),
    ("crypto_trader", "Tr@d1ng_Algo_Secure"),
    ("wallet_user", "W@llet_Us3r_Pass_01"),
    ("validator_node", "V@lidat0r_Node_Key9"),
    ("defi_analyst", "D3Fi_Pr0tocol@Check"),
    ("market_bot", "M@rket_D4ta_Stream#"),
    ("forum_moderator", "F0rum_M0d3rator@Lviv"),
    ("security_admin", "S3cur1ty@Admin_2025!"),
    ("key_custodian", "Pr1vate_K3ys@Vault#"),
)

users_db = []


class ValidationError(Exception):
    """Власний виняток: пароль не відповідає вимогам політики."""


def generate_hash(password: str, salt: str = "00000") -> str:
    """Повертає sha512-хеш від конкатенації пароля та солі."""
    if not password or not salt:
        raise ValueError("Пароль і сіль не можуть бути порожніми")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValidationError(
            f"Пароль коротший за {MIN_PASSWORD_LENGTH} символів"
        )
    hasher = hashlib.new(HASH_ALGORITHM)
    hasher.update((password + salt).encode("utf-8"))
    return hasher.hexdigest()


def create_user(username, password):
    """Створює запис користувача: (логін, хеш пароля)."""
    return username, generate_hash(password, SALT)


def create_users(users_list):
    """Хешує паролі всіх користувачів і записує їх у users.csv."""
    os.makedirs(DATA_DIR, exist_ok=True)
    created = 0
    with open(USERS_FILE, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        for username, password in users_list:
            try:
                writer.writerow(create_user(username, password))
                created += 1
            except (ValueError, ValidationError) as error:
                print(f"[!] Користувача {username} пропущено: {error}")
    print(f"[+] Записано {created} користувачів у {USERS_FILE}")


def read_users():
    """Зчитує CSV-базу у глобальний список users_db."""
    users_db.clear()
    with open(USERS_FILE, newline="", encoding="utf-8") as file:
        for row in csv.reader(file):
            if len(row) == 2:
                users_db.append((row[0], row[1]))
    return users_db


def print_users(db):
    """Виводить базу користувачів у вигляді таблиці."""
    print(f"{'№':>3} | {'Логін':<18} | Хеш (sha512, перші 32 символи)")
    print("-" * 75)
    for number, (username, hash_value) in enumerate(db, 1):
        print(f"{number:>3} | {username:<18} | {hash_value[:32]}...")


def write_log(entry):
    """Додає подію до журналу log.json (список подій)."""
    os.makedirs(DATA_DIR, exist_ok=True)
    events = []
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, encoding="utf-8") as file:
                events = json.load(file)
        except json.JSONDecodeError:
            events = []
    events.append(entry)
    with open(LOG_FILE, "w", encoding="utf-8") as file:
        json.dump(events, file, ensure_ascii=False, indent=2)


def log_event(func):
    """Декоратор: записує кожну спробу входу у log.json.

    Пароль у журнал не потрапляє — замість нього пишеться "***".
    """

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        username = args[0] if args else kwargs.get("username", "")
        safe_args = [username, "***"] if args else []
        safe_kwargs = {
            key: ("***" if key == "password" else value)
            for key, value in kwargs.items()
        }
        result = False
        try:
            result = func(*args, **kwargs)
            return result
        finally:
            write_log(
                {
                    "event": "login",
                    "user": username,
                    "result": "success" if result else "failure",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "args": safe_args,
                    "kwargs": safe_kwargs,
                }
            )

    return wrapper


@log_event
def login(username: str, password: str) -> bool:
    """Перевіряє логін і пароль за базою users_db."""
    if not username or not password:
        raise ValueError("Логін і пароль не можуть бути порожніми")
    stored = dict(users_db).get(username)
    if stored is None:
        return False
    try:
        return generate_hash(password, SALT) == stored
    except ValidationError:
        return False


def try_login(username, password):
    """Безпечна обгортка над login() з обробкою винятків."""
    try:
        ok = login(username, password)
        status = "УСПІХ" if ok else "ВІДМОВА"
        print(f"login({username!r}) -> {status}")
    except ValueError as error:
        print(f"login({username!r}) -> ПОМИЛКА ValueError: {error}")
    except (PermissionError, FileNotFoundError, IOError) as error:  # noqa: UP024
        print(f"Помилка роботи з журналом: {error}")


def demo_hash_errors():
    """Демонструє винятки функції generate_hash."""
    print("\nПеревірка винятків generate_hash:")
    for password, salt in (("", SALT), ("ShortPass1!", SALT)):
        try:
            generate_hash(password, salt)
        except ValidationError as error:
            print(f"  ValidationError: {error}")
        except ValueError as error:
            print(f"  ValueError: {error}")


def run_task3():
    """Запуск завдання 3: реєстрація, читання бази, вхід, журнал."""
    print(
        f"Алгоритм: {HASH_ALGORITHM}, "
        f"мін. довжина: {MIN_PASSWORD_LENGTH}, сіль: {SALT}"
    )
    try:
        create_users(users_to_register)
        read_users()
        print()
        print_users(users_db)
        demo_hash_errors()

        print("\nСпроби входу:")
        try_login("blockchain_dev", "Bl0ckch@in_Dev_2025")
        try_login("crypto_trader", "Tr@d1ng_Algo_Secure")
        try_login("wallet_user", "wrong_password_123")
        try_login("unknown_user", "S0me@Password_2025")
        try_login("key_custodian", "short")
        try_login("", "")
        print(f"\nЖурнал подій збережено у {LOG_FILE}")
    except FileNotFoundError as error:
        print(f"Файл не знайдено: {error}")
    except PermissionError as error:
        print(f"Немає прав доступу до файлу: {error}")
    except ValidationError as error:
        print(f"Помилка валідації: {error}")
    except ValueError as error:
        print(f"Некоректне значення: {error}")
    except IOError as error:  # noqa: UP024
        print(f"Помилка вводу-виводу: {error}")


if __name__ == "__main__":
    run_task3()
