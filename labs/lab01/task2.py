"""Завдання 2: багаторівнева система контролю доступу (варіант 14)."""

USERS = {
    "blockchain_dev": {
        "role": "blockchain_developer",
        "clearance": 3,
        "department": "Blockchain",
        "active": True,
    },
    "smart_contract_auditor": {
        "role": "contract_auditor",
        "clearance": 3,
        "department": "Audit",
        "active": True,
    },
    "crypto_trader": {
        "role": "trader",
        "clearance": 2,
        "department": "Trading",
        "active": True,
    },
    "wallet_user": {
        "role": "wallet_user",
        "clearance": 1,
        "department": "Users",
        "active": True,
    },
    "mining_pool": {
        "role": "miner",
        "clearance": 1,
        "department": "Mining",
        "active": False,
    },
}
RESOURCES = [
    ("smart_contracts", 3),
    ("audit_reports", 3),
    ("trading_algorithms", 2),
    ("wallet_interface", 1),
    ("private_keys", 3),
    ("public_blockchain", 1),
    ("defi_protocols", 3),
    ("validator_nodes", 3),
    ("market_data", 2),
    ("community_forum", 1),
]
SECURITY_LEVELS = (
    "Public Blockchain",
    "Permissioned",
    "Private Network",
    "Institutional",
)
BLOCKED_USERS = {"mining_pool", "flash_loan_attack", "rug_pull_scam"}

# Логіни, яких немає в системі, — для перевірки гілки "User not found"
EXTRA_LOGINS = ("flash_loan_attack", "unknown_user")


def level_name(level):
    """Повертає текстову назву рівня безпеки (1..4)."""
    return SECURITY_LEVELS[level - 1]


def print_resources(resources):
    """Виводить список ресурсів з текстовими рівнями безпеки."""
    print(f"{'Ресурс':<20} | Рівень безпеки")
    print("-" * 42)
    for name, level in resources:
        print(f"{name:<20} | {level} - {level_name(level)}")


def check_access(username, resource_level, users, blocked):
    """Перевіряє доступ користувача до ресурсу.

    Повертає кортеж (рішення, причина).
    """
    user = users.get(username)
    if user is None:
        return "DENY", "User not found"
    if username in blocked:
        return "DENY", "User is blocked"
    if not user["active"]:
        return "DENY", "Account inactive"
    if user["clearance"] >= resource_level:
        return "ALLOW", ""
    return "DENY", "Insufficient clearance"


def run_task2():
    """Запускає перевірку доступу всіх користувачів до всіх ресурсів."""
    print_resources(RESOURCES)
    print()

    logins = list(USERS) + list(EXTRA_LOGINS)
    stats = {"ALLOW": 0, "DENY": 0}
    for username in logins:
        for resource, level in RESOURCES:
            decision, reason = check_access(
                username, level, USERS, BLOCKED_USERS
            )
            stats[decision] += 1
            line = f"user={username} resource={resource} -> {decision}"
            if reason:
                line += f" ({reason})"
            print(line)
        print()
    print(
        f"Усього перевірок: {sum(stats.values())}, "
        f"ALLOW: {stats['ALLOW']}, DENY: {stats['DENY']}"
    )


if __name__ == "__main__":
    run_task2()
