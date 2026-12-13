"""Завдання 2 (варіант 14): агрегатор інцидентів та сповіщень EDR/антивіруса.

Утиліта читає JSON-журнал антивірусної системи, фільтрує події за рівнем
критичності, агрегує інциденти за хостами та типами загроз, знаходить
неліквідовані загрози та експортує агрегований звіт у CSV.
"""

import argparse
import csv
import json
import logging
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("edr_aggregator")

SEVERITY_LEVELS = ("Low", "Medium", "High", "Critical")
SEVERITY_RANK = {name: rank for rank, name in enumerate(SEVERITY_LEVELS)}
RESOLVED_ACTIONS = {"Quarantined", "Deleted"}
REQUIRED_FIELDS = (
    "AlertID",
    "Timestamp",
    "Hostname",
    "ThreatName",
    "Severity",
    "ActionTaken",
)
HOSTNAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,62}$")
ALERT_ID_PATTERN = re.compile(r"^[A-Za-z0-9-]+$")

DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "data" / "data_v14"
DEFAULT_EDR_LOG = DEFAULT_DATA_DIR / "edr_events.json"


@dataclass
class EdrEvent:
    """Одна подія EDR/антивіруса після валідації."""

    alert_id: str
    timestamp: datetime
    hostname: str
    threat_name: str
    severity: str
    action_taken: str

    @property
    def is_resolved(self):
        """Загрозу ліквідовано, якщо її поміщено в карантин або видалено."""
        return self.action_taken in RESOLVED_ACTIONS

    @property
    def rank(self):
        """Числовий рівень критичності (0 - Low ... 3 - Critical)."""
        return SEVERITY_RANK[self.severity]


def severity_type(value):
    """Тип для argparse: рівень критичності без урахування регістру."""
    for level in SEVERITY_LEVELS:
        if value.lower() == level.lower():
            return level
    choices = ", ".join(SEVERITY_LEVELS)
    raise argparse.ArgumentTypeError(
        f"невідомий рівень {value!r}; допустимі: {choices}"
    )


def parse_event(raw):
    """Перевіряє один запис журналу і повертає EdrEvent."""
    if not isinstance(raw, dict):
        raise ValueError("запис не є JSON-об'єктом")
    missing = [name for name in REQUIRED_FIELDS if not raw.get(name)]
    if missing:
        raise ValueError(f"відсутні поля: {', '.join(missing)}")
    if not ALERT_ID_PATTERN.match(str(raw["AlertID"])):
        raise ValueError(f"некоректний AlertID {raw['AlertID']!r}")
    if not HOSTNAME_PATTERN.match(raw["Hostname"]):
        raise ValueError(f"некоректне ім'я хоста {raw['Hostname']!r}")
    severity = raw["Severity"].strip().capitalize()
    if severity not in SEVERITY_RANK:
        raise ValueError(f"невідомий Severity {raw['Severity']!r}")
    try:
        timestamp = datetime.fromisoformat(raw["Timestamp"])
    except (TypeError, ValueError) as error:
        raise ValueError(f"некоректний Timestamp {raw['Timestamp']!r}") from (
            error
        )
    return EdrEvent(
        alert_id=str(raw["AlertID"]),
        timestamp=timestamp,
        hostname=raw["Hostname"].upper(),
        threat_name=raw["ThreatName"].strip(),
        severity=severity,
        action_taken=raw["ActionTaken"].strip(),
    )


def load_events(path):
    """Завантажує й валідує події; некоректні записи пропускає з логом."""
    logger.info("Aggregating EDR alerts from %s...", path)
    with path.open(encoding="utf-8") as file:
        data = json.load(file)
    if isinstance(data, dict):
        data = data.get("events", [])
    if not isinstance(data, list):
        raise ValueError("JSON має містити список подій")

    events = []
    invalid = 0
    for index, raw in enumerate(data, 1):
        try:
            events.append(parse_event(raw))
        except ValueError as error:
            invalid += 1
            logger.warning("Record #%d skipped: %s", index, error)
    logger.info(
        "Processed %d antivirus incident events (%d invalid skipped).",
        len(events),
        invalid,
    )
    return events, invalid


def filter_by_severity(events, min_severity):
    """Залишає події з рівнем не нижче min_severity."""
    min_rank = SEVERITY_RANK[min_severity]
    return [event for event in events if event.rank >= min_rank]


def aggregate(events):
    """Агрегує інциденти: хост -> загроза -> кількість (defaultdict)."""
    matrix = defaultdict(lambda: defaultdict(int))
    max_severity = {}
    unresolved = defaultdict(int)
    for event in events:
        key = (event.hostname, event.threat_name)
        matrix[event.hostname][event.threat_name] += 1
        current = max_severity.get(key)
        if current is None or event.rank > SEVERITY_RANK[current]:
            max_severity[key] = event.severity
        if not event.is_resolved:
            unresolved[key] += 1
    return matrix, max_severity, unresolved


def find_unresolved(events):
    """Повертає неліквідовані загрози, від найкритичніших."""
    result = [event for event in events if not event.is_resolved]
    result.sort(key=lambda e: (-e.rank, e.timestamp))
    return result


def export_csv(path, matrix, max_severity, unresolved):
    """Зберігає агреговану матрицю інцидентів у CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for host, threats in matrix.items():
        for threat, count in threats.items():
            key = (host, threat)
            rows.append(
                (host, threat, max_severity[key], count, unresolved[key])
            )
    rows.sort(key=lambda r: (-SEVERITY_RANK[r[2]], -r[3], r[0], r[1]))
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                "Hostname",
                "ThreatName",
                "MaxSeverity",
                "Incidents",
                "Unresolved",
            ]
        )
        writer.writerows(rows)
    return len(rows)


def print_report(events, filtered, unresolved_events, matrix, args):
    """Виводить підсумковий звіт у консоль."""
    distribution = Counter(event.severity for event in events)
    print("=== Severity Distribution ===")
    for level in reversed(SEVERITY_LEVELS):
        print(f"{level:<9}: {distribution.get(level, 0)}")

    print(
        f"\nFilter --min-severity {args.min_severity}: "
        f"{len(filtered)} of {len(events)} events"
    )
    period_from = min(e.timestamp for e in events)
    period_to = max(e.timestamp for e in events)
    print(f"Time range: {period_from} - {period_to}")

    print(
        "\n=== Unresolved Security Threats "
        "(Action Not Quarantined/Deleted) ==="
    )
    if not unresolved_events:
        print("None")
    for event in unresolved_events:
        print(
            f"[{event.severity.upper()}] Host: {event.hostname} | "
            f"Threat: {event.threat_name} | Action: {event.action_taken} "
            f"| {event.timestamp:%Y-%m-%d %H:%M} | ID: {event.alert_id}"
        )

    print("\n=== Top Affected Hosts ===")
    host_totals = Counter(
        {host: sum(threats.values()) for host, threats in matrix.items()}
    )
    for place, (host, total) in enumerate(
        host_totals.most_common(args.top), 1
    ):
        print(f"{place}. {host} ({total} threats)")

    print("\n=== Top Threat Types ===")
    threat_totals = Counter()
    for threats in matrix.values():
        threat_totals.update(threats)
    for place, (threat, total) in enumerate(
        threat_totals.most_common(args.top), 1
    ):
        print(f"{place}. {threat} ({total})")


def configure_logging(log_file):
    """Налаштовує логування в консоль і (за потреби) у файл."""
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
    logger.addHandler(console)
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        )
        logger.addHandler(file_handler)


def add_arguments(parser):
    """Додає аргументи CLI утиліти до парсера argparse."""
    parser.add_argument(
        "--edr-log",
        type=Path,
        default=DEFAULT_EDR_LOG,
        help="шлях до JSON-журналу EDR (default: data_v14/edr_events.json)",
    )
    parser.add_argument(
        "--min-severity",
        type=severity_type,
        default="Low",
        help="мінімальний рівень: Low, Medium, High, Critical (default: Low)",
    )
    parser.add_argument(
        "--out-csv",
        type=Path,
        default=None,
        help="шлях до CSV-звіту (default: поруч із журналом, edr_summary.csv)",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=None,
        help="файл журналу роботи (default: поруч із журналом, edr_audit.log)",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=5,
        help="кількість хостів і загроз у топі (default: 5)",
    )
    return parser


def run_analysis(args):
    """Виконує аналіз; повертає код завершення (0 - успіх, 1 - помилка)."""
    edr_log = args.edr_log
    out_csv = args.out_csv or edr_log.with_name("edr_summary.csv")
    log_file = args.log_file or edr_log.with_name("edr_audit.log")
    configure_logging(log_file)

    if args.top <= 0:
        logger.error("--top must be a positive number")
        return 1
    try:
        events, _ = load_events(edr_log)
    except FileNotFoundError:
        logger.error("EDR log not found: %s", edr_log)
        return 1
    except PermissionError:
        logger.error("No permission to read: %s", edr_log)
        return 1
    except (json.JSONDecodeError, ValueError) as error:
        logger.error("Invalid EDR log format: %s", error)
        return 1

    if not events:
        logger.error("No valid events found in %s", edr_log)
        return 1

    filtered = filter_by_severity(events, args.min_severity)
    matrix, max_severity, unresolved = aggregate(filtered)
    unresolved_events = find_unresolved(filtered)

    print_report(events, filtered, unresolved_events, matrix, args)
    print()
    for event in unresolved_events:
        logger.error(
            "Unresolved %s threat %s on %s (action: %s, id: %s)",
            event.severity,
            event.threat_name,
            event.hostname,
            event.action_taken,
            event.alert_id,
        )

    try:
        rows = export_csv(out_csv, matrix, max_severity, unresolved)
    except OSError as error:
        logger.error("Cannot write report %s: %s", out_csv, error)
        return 1
    logger.info(
        "Aggregated incident matrix saved to %s (%d rows)", out_csv, rows
    )
    logger.info("Audit log written to %s", log_file)
    return 0


def main(argv=None):
    """Точка входу для окремого запуску модуля."""
    parser = argparse.ArgumentParser(
        description="EDR / antivirus incident aggregator (variant 14)"
    )
    add_arguments(parser)
    return run_analysis(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
