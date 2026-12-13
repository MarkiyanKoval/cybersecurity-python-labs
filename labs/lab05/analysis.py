"""Очищення первинної таблиці, групові зведення, NumPy та кореляція."""

import math
import re
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd
from scipy import stats

GROUPS = ("group-1", "group-2", "group-3", "group-4")
MISSING_Y_TEXT = {"", "—"}
DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}")
NUMBER_PATTERN = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)")
NON_FINITE_TEXT = {"nan", "+nan", "-nan", "inf", "+inf", "-inf", "infinity"}
MIN_PAIRS = 3

OK = "ok"
INSUFFICIENT_DATA = "insufficient_data"
CONSTANT_INPUT = "constant_input"


class CalculationError(ArithmeticError):
    """Обчислення дало NaN або нескінченність."""


class NoValidRowsError(ValueError):
    """Після очищення не залишилося придатних рядків."""


@dataclass
class CleaningResult:
    """Результат очищення: чиста таблиця, відхилення та показники якості."""

    clean: pd.DataFrame
    rejected: pd.DataFrame
    quality: dict[str, int]


# ---------- Перевірка окремих значень ----------


def parse_number(text: str) -> tuple[float | None, str | None]:
    """Перетворити текст на скінченне невід'ємне число.

    Повертає (число, None) або (None, причина помилки).
    """
    value = str(text).strip().replace(",", ".")
    if value.lower() in NON_FINITE_TEXT:
        return None, "NaN або нескінченність"
    if not NUMBER_PATTERN.fullmatch(value):
        return None, f"некоректне число {text!r}"
    number = float(value)
    if not math.isfinite(number):
        return None, "NaN або нескінченність"
    if number < 0:
        return None, f"від'ємне число {text!r}"
    return number, None


def is_valid_date(text: str) -> bool:
    """Реальна календарна дата точно у форматі YYYY-MM-DD."""
    if not DATE_PATTERN.fullmatch(text):
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def rejection_reason(row: pd.Series) -> str | None:
    """Перша конкретна причина непридатності рядка або None."""
    if not str(row["record_id"]).strip():
        return "порожній record_id"
    if not is_valid_date(str(row["observed_at"])):
        return f"некоректна дата {row['observed_at']!r}"
    if row["group"] not in GROUPS:
        return f"невідома група {row['group']!r}"
    if not str(row["x"]).strip():
        return "відсутнє значення x"
    _, error = parse_number(row["x"])
    if error:
        return f"x: {error}"
    y_text = str(row["y"]).strip()
    if y_text not in MISSING_Y_TEXT:
        _, error = parse_number(y_text)
        if error:
            return f"y: {error}"
    return None


def _y_value(text: str) -> float:
    """Числове y або NaN для дозволеного пропуску."""
    text = str(text).strip()
    if text in MISSING_Y_TEXT:
        return math.nan
    return parse_number(text)[0]


# ---------- Очищення ----------


def clean_table(raw: pd.DataFrame) -> CleaningResult:
    """Перевірити, відхилити непридатні рядки й прибрати дублікати.

    Порядок рядків raw має відповідати порядку карток: page_1, page_2.
    """
    raw = raw.reset_index(drop=True)
    reasons = raw.apply(rejection_reason, axis=1, result_type="reduce")
    if raw.empty:
        reasons = pd.Series(dtype=object)
    bad = reasons.notna()

    rejected = raw.loc[bad].copy()
    rejected["reason"] = reasons[bad]

    valid = raw.loc[~bad].copy()
    duplicates = valid.duplicated(subset="record_id", keep="first")
    clean = valid.loc[~duplicates].copy()

    clean["x"] = clean["x"].map(lambda text: parse_number(text)[0])
    clean["x"] = clean["x"].astype("float64")
    clean["y"] = clean["y"].map(_y_value).astype("float64")
    clean["observed_at"] = pd.to_datetime(
        clean["observed_at"], format="%Y-%m-%d"
    )
    clean = clean[
        [
            "record_id",
            "observed_at",
            "group",
            "x",
            "y",
            "source_file",
            "card_index",
        ]
    ].reset_index(drop=True)

    quality = {
        "raw_count": len(raw),
        "rejected_count": int(bad.sum()),
        "duplicate_count": int(duplicates.sum()),
        "clean_count": len(clean),
        "missing_y_count": int(clean["y"].isna().sum()),
    }
    total = (
        quality["rejected_count"]
        + quality["duplicate_count"]
        + quality["clean_count"]
    )
    if quality["raw_count"] != total:
        raise CalculationError("порушено баланс кількості рядків")
    return CleaningResult(clean, rejected.reset_index(drop=True), quality)


# ---------- Зведення ----------


def group_summary(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Зведення за групами: кількості, середнє, медіана, y >= T."""
    grouped = clean.groupby("group", sort=True)
    summary = grouped.agg(
        rows=("y", "size"),
        known_y=("y", "count"),
        mean_y=("y", "mean"),
        median_y=("y", "median"),
    )
    summary["missing_y"] = summary["rows"] - summary["known_y"]
    # NaN >= T дає False, тому невідомі y не потрапляють до відбору.
    summary["above_count"] = (
        (clean["y"] >= threshold).groupby(clean["group"]).sum().astype(int)
    )
    summary = summary.reset_index()
    return summary[
        [
            "group",
            "rows",
            "known_y",
            "missing_y",
            "mean_y",
            "median_y",
            "above_count",
        ]
    ]


def numpy_summary(clean: pd.DataFrame) -> dict[str, float | None]:
    """Середнє та стандартне відхилення (ddof=0) відомих y."""
    values = clean["y"].dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    if not np.all(np.isfinite(values)):
        raise CalculationError("масив y містить нескінченні значення")
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=0))
    if not (math.isfinite(mean) and math.isfinite(std)):
        raise CalculationError(
            "середнє або стандартне відхилення не скінченне"
        )
    return {"mean_y": mean, "std_y": std}


def correlation(x: pd.Series, y: pd.Series) -> dict[str, object]:
    """Коефіцієнт Пірсона для повних пар (x, y) зі статусом."""
    complete = x.notna() & y.notna()  # одна маска зберігає пари
    xs = x[complete].to_numpy(dtype=float)
    ys = y[complete].to_numpy(dtype=float)
    pairs = int(complete.sum())
    if pairs < MIN_PAIRS:
        return {"pairs": pairs, "r": None, "status": INSUFFICIENT_DATA}
    if np.ptp(xs) == 0 or np.ptp(ys) == 0:
        return {"pairs": pairs, "r": None, "status": CONSTANT_INPUT}
    r = float(stats.pearsonr(xs, ys).statistic)
    if not math.isfinite(r):
        raise CalculationError("коефіцієнт кореляції не скінченний")
    return {"pairs": pairs, "r": r, "status": OK}


def correlations(clean: pd.DataFrame) -> dict[str, object]:
    """Кореляція для всього набору та окремо для кожної групи."""
    by_group = {
        group: correlation(part["x"], part["y"])
        for group, part in clean.groupby("group", sort=True)
    }
    return {
        "overall": correlation(clean["x"], clean["y"]),
        "by_group": by_group,
    }


def build_summary(
    variant: int,
    threshold: float,
    quality: dict[str, int],
    numbers: dict[str, float | None],
    corr: dict[str, object],
) -> dict[str, object]:
    """Структура summary.json (числа Python, невизначене — None)."""
    return {
        "variant": variant,
        "threshold": threshold,
        "quality": {key: int(value) for key, value in quality.items()},
        "numpy_summary": numbers,
        "correlation": corr,
    }


def conclusion(
    summary: pd.DataFrame, corr: dict[str, object], threshold: float
) -> list[str]:
    """Короткий текстовий висновок за відбором і кореляцією."""
    lines = []
    best = summary["above_count"].max()
    leaders = summary.loc[summary["above_count"] == best, "group"].tolist()
    lines.append(
        f"Найбільше записів з y >= {threshold}: {', '.join(leaders)} ({best})"
    )
    overall = corr["overall"]
    if overall["status"] == OK:
        lines.append(
            f"Загальний r = {overall['r']:.3f} за {overall['pairs']} парами"
        )
    else:
        lines.append(f"Загальна кореляція: {overall['status']}")
    for group, result in corr["by_group"].items():
        value = f"{result['r']:.3f}" if result["r"] is not None else "null"
        pairs, status = result["pairs"], result["status"]
        lines.append(f"  {group}: r = {value}, пар {pairs}, {status}")
    return lines
