"""Лабораторна робота №2: команди demo (завдання 1) та analyze (завдання 2).

Запуск з кореня репозиторію:
    python -m labs.lab02.main demo
    python -m labs.lab02.main analyze --min-severity High
"""

import argparse
import os
import sys
from datetime import timedelta

sys.path.append(
    os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
)

from labs.lab02.task1 import (  # noqa: E402
    SESSION_TIMEOUT_SEC,
    Admin,
    AuditLog,
    Session,
    User,
    UserAccount,
)
from labs.lab02.task2 import add_arguments, run_analysis  # noqa: E402
from shared.student import (  # noqa: E402
    GROUP_NAME,
    STUDENT_NAME,
    VARIANT_NUMBER,
)


def title(text):
    """Виводить заголовок кроку демонстрації."""
    print(f"\n--- {text} ---")


def run_demo():
    """Сценарій демонстрації класів завдання 1."""
    print(f"ЛР №2 | {STUDENT_NAME} | {GROUP_NAME} | Варіант {VARIANT_NUMBER}")
    print("=== Завдання 1. Модель користувача та облікового запису ===")

    title("1. Створення користувача (пароль зберігається як PBKDF2-хеш)")
    user = User("m_koval", "m_koval@lpnu.ua", role="analyst")
    user.set_password("Edr@Analyst_2026!")
    print(user)
    audit = AuditLog()
    account = UserAccount(user, audit)
    print(account)

    title("2. Невдалий та успішний вхід")
    print(
        "Неправильний пароль:", account.login("m_koval", "qwerty", "10.0.0.5")
    )
    print(
        "Чужий логін:", account.login("admin", "Edr@Analyst_2026!", "10.0.0.5")
    )
    ok = account.login("m_koval", "Edr@Analyst_2026!", "10.0.0.5")
    print("Правильний пароль:", ok)
    print(account["session"])
    print("is_authenticated():", account.is_authenticated())

    title("3. Зміна email з валідацією (@property)")
    for new_email in ("koval.m@lpnu", "1user@lpnu.ua", "koval_m@lpnu.edu.ua"):
        try:
            user.email = new_email
            print(f"OK: {new_email} -> {user.email}")
        except ValueError as error:
            print(f"ValueError: {error}")

    title("4. Адміністратор (наслідування від User)")
    admin = Admin("sec_admin", "sec_admin@lpnu.ua", permissions=["read_logs"])
    admin.set_password("Adm1n#Secure_2026")
    admin.grant_permission("isolate_host")
    admin.grant_permission("delete_threat")
    print(admin)
    print(
        "has_permission('isolate_host'):", admin.has_permission("isolate_host")
    )
    admin.revoke_permission("delete_threat")
    print("Після revoke:", admin)
    print(
        "has_permission('delete_threat'):",
        admin.has_permission("delete_threat"),
    )

    title("5. __getitem__ / __setitem__")
    print('account["user"]:', account["user"])
    for key in ("password_hash", "_User__password_hash"):
        try:
            account[key]
        except KeyError as error:
            print(f"KeyError: {error}")
    try:
        account["user"] = "not a user"
    except TypeError as error:
        print(f"TypeError: {error}")
    print("Чи видно хеш у __str__:", "hash" in str(user))

    title("6. Завершення сеансу за тайм-аутом")
    account["session"].last_activity -= timedelta(
        seconds=SESSION_TIMEOUT_SEC + 1
    )
    print(f"Минуло {SESSION_TIMEOUT_SEC + 1} с без активності")
    print("is_authenticated():", account.is_authenticated())
    try:
        Session("10.0.0.5").is_active(0)
    except ValueError as error:
        print(f"is_active(0) -> ValueError: {error}")

    title("7. Повторний вхід і вихід із системи")
    account.login("m_koval", "Edr@Analyst_2026!", "10.0.0.7")
    print("is_authenticated():", account.is_authenticated())
    print("logout():", account.logout())
    print("is_authenticated():", account.is_authenticated())

    title("8. Деактивований користувач")
    user.deactivate()
    print(user)
    ok = account.login("m_koval", "Edr@Analyst_2026!", "10.0.0.7")
    print("Вхід із правильним паролем:", ok)

    title(f"9. Журнал аудиту ({len(audit)} записів)")
    audit.show_all()
    return 0


def build_parser():
    """Створює парсер із підкомандами demo та analyze."""
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab02.main",
        description="ЛР №2: ООП-демонстрація та EDR-агрегатор (варіант 14)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("demo", help="демонстрація класів завдання 1")
    analyze = subparsers.add_parser(
        "analyze", help="агрегатор інцидентів EDR (завдання 2)"
    )
    add_arguments(analyze)
    return parser


def main(argv=None):
    """Головна функція: розбір аргументів і запуск обраної команди."""
    args = build_parser().parse_args(argv)
    if args.command == "demo":
        return run_demo()
    return run_analysis(args)


if __name__ == "__main__":
    raise SystemExit(main())
