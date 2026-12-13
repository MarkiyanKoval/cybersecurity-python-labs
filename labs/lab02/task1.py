"""Завдання 1: модель користувача, сеансу, журналу аудиту та облікового запису.

Демонстрація цих класів запускається з main.py командою
``python -m labs.lab02.main demo`` і не виконується при імпорті модуля.
"""

import hashlib
import hmac
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

PBKDF2_ITERATIONS = 200_000
SALT_SIZE = 16
SESSION_TIMEOUT_SEC = 900

# Локальна частина: латинська літера + ще 2-63 символи [A-Za-z0-9_],
# далі @ і доменне ім'я з принаймні однією крапкою.
EMAIL_PATTERN = re.compile(
    r"^[A-Za-z][A-Za-z0-9_]{2,63}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$"
)


def utc_now():
    """Повертає поточний час UTC із часовим поясом."""
    return datetime.now(timezone.utc)


class User:
    """Користувач системи з безпечним зберіганням пароля."""

    def __init__(self, username, email, role="user", active=True):
        """Створює користувача; пароль задається окремо set_password()."""
        if not username:
            raise ValueError("Ім'я користувача не може бути порожнім")
        self.username = username
        self.email = email  # перевірка через сетер @property
        self.role = role
        self.active = active
        self.__password_hash = None
        self.__password_salt = None

    @property
    def email(self):
        """Повертає адресу електронної пошти."""
        return self._email

    @email.setter
    def email(self, value):
        """Встановлює email після перевірки регулярним виразом."""
        if not isinstance(value, str) or not EMAIL_PATTERN.match(value):
            raise ValueError(f"Некоректний email: {value!r}")
        self._email = value

    def set_password(self, password):
        """Зберігає PBKDF2-хеш пароля з новою випадковою сіллю."""
        if not password:
            raise ValueError("Пароль не може бути порожнім")
        self.__password_salt = os.urandom(SALT_SIZE)
        self.__password_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            self.__password_salt,
            PBKDF2_ITERATIONS,
        )

    def check_password(self, password):
        """Перевіряє пароль, порівнюючи хеші за сталий час."""
        if self.__password_hash is None or not password:
            return False
        candidate = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            self.__password_salt,
            PBKDF2_ITERATIONS,
        )
        return hmac.compare_digest(candidate, self.__password_hash)

    def deactivate(self):
        """Блокує обліковий запис користувача."""
        self.active = False

    def __str__(self):
        """Текстове подання без пароля, хешу та солі."""
        status = "active" if self.active else "inactive"
        return (
            f"{type(self).__name__}({self.username}, {self.email}, "
            f"{self.role}, {status})"
        )


class Admin(User):
    """Адміністратор: користувач із набором дозволів (наслідування)."""

    def __init__(
        self, username, email, permissions=None, role="admin", active=True
    ):
        """Створює адміністратора; permissions=None замість set()."""
        super().__init__(username, email, role=role, active=active)
        self.permissions = set(permissions or ())

    def grant_permission(self, permission):
        """Надає дозвіл."""
        self.permissions.add(permission)

    def revoke_permission(self, permission):
        """Відкликає дозвіл (якщо його немає — нічого не робить)."""
        self.permissions.discard(permission)

    def has_permission(self, permission):
        """Перевіряє наявність дозволу."""
        return permission in self.permissions

    def __str__(self):
        """Текстове подання разом зі списком дозволів."""
        perms = ", ".join(sorted(self.permissions)) or "none"
        return f"{super().__str__()} permissions=[{perms}]"


class Session:
    """Сеанс користувача з часом входу та останньої активності (UTC)."""

    def __init__(self, ip):
        """Створює сеанс для IP-адреси."""
        self.ip = ip
        self.login_time = utc_now()
        self.last_activity = self.login_time

    def touch(self):
        """Оновлює час останньої активності."""
        self.last_activity = utc_now()

    def is_active(self, timeout_sec):
        """Перевіряє, чи не минув тайм-аут від останньої активності."""
        if timeout_sec <= 0:
            raise ValueError("timeout_sec має бути додатним")
        idle = utc_now() - self.last_activity
        return idle <= timedelta(seconds=timeout_sec)

    def __str__(self):
        """Текстове подання сеансу."""
        return (
            f"Session(ip={self.ip}, "
            f"login={self.login_time:%Y-%m-%d %H:%M:%S} UTC)"
        )


@dataclass(frozen=True)
class AuditRecord:
    """Один запис журналу аудиту (незмінний)."""

    username: str
    action: str
    timestamp: datetime = field(default_factory=utc_now)

    def __str__(self):
        """Рядок журналу у форматі 'час | користувач | дія'."""
        return (
            f"{self.timestamp:%Y-%m-%d %H:%M:%S} UTC | "
            f"{self.username:<10} | {self.action}"
        )


class AuditLog:
    """Журнал аудиту подій входу та виходу."""

    def __init__(self):
        """Створює порожній журнал."""
        self.records = []

    def add_log(self, username, action):
        """Додає запис; паролі в журнал ніколи не передаються."""
        record = AuditRecord(username=username, action=action)
        self.records.append(record)
        return record

    def show_all(self):
        """Виводить усі записи журналу."""
        for record in self.records:
            print(f"  {record}")

    def __len__(self):
        """Кількість записів у журналі."""
        return len(self.records)


class UserAccount:
    """Обліковий запис: композиція User, Session та AuditLog."""

    _ALLOWED_TYPES = {
        "user": User,
        "session": (Session, type(None)),
        "audit_log": AuditLog,
    }

    def __init__(self, user, audit_log=None):
        """Об'єднує користувача, сеанс (спочатку немає) та журнал."""
        self.user = user
        self.session = None
        self.audit_log = audit_log if audit_log is not None else AuditLog()

    def login(self, username, password, ip):
        """Виконує вхід; сеанс створюється лише після успішної перевірки."""
        ok = (
            username == self.user.username
            and self.user.active
            and self.user.check_password(password)
        )
        if not ok:
            self.audit_log.add_log(username, "login_failure")
            return False
        self.session = Session(ip)
        self.session.touch()
        self.audit_log.add_log(username, f"login_success (ip={ip})")
        return True

    def is_authenticated(self):
        """Перевіряє наявність і чинність сеансу (без подовження)."""
        if self.session is None:
            return False
        if not self.session.is_active(SESSION_TIMEOUT_SEC):
            self.audit_log.add_log(self.user.username, "session_timeout")
            self.session = None
            return False
        return True

    def logout(self):
        """Завершує сеанс і фіксує подію в журналі."""
        if self.session is None:
            return False
        self.session = None
        self.audit_log.add_log(self.user.username, "logout")
        return True

    def __getitem__(self, key):
        """Доступ до дозволених атрибутів: account["user"] тощо."""
        if key not in self._ALLOWED_TYPES:
            raise KeyError(f"Недозволений ключ: {key!r}")
        return getattr(self, key)

    def __setitem__(self, key, value):
        """Зміна дозволених атрибутів із перевіркою типу."""
        if key not in self._ALLOWED_TYPES:
            raise KeyError(f"Недозволений ключ: {key!r}")
        if not isinstance(value, self._ALLOWED_TYPES[key]):
            raise TypeError(f"Неправильний тип для {key!r}")
        setattr(self, key, value)

    def __str__(self):
        """Текстове подання облікового запису."""
        state = "authenticated" if self.session else "logged out"
        return f"UserAccount({self.user.username}, {state})"
