"""Тести ЛР №5: розбір HTML, очищення, зведення, NumPy, кореляція, CLI."""

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from labs.lab05 import main as cli
from labs.lab05.analysis import (
    build_summary,
    clean_table,
    correlation,
    correlations,
    group_summary,
    numpy_summary,
    parse_number,
)
from labs.lab05.parsing import PageStructureError, load_raw_table, parse_page

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "variant_14"


def card(record_id="T-1", date="2026-10-19", group="group-1", x="1", y="2"):
    """HTML однієї картки; None — поле відсутнє."""
    parts = [f'<article class="measurement" data-id="{record_id}">']
    if date is not None:
        parts.append(f'<time datetime="{date}">Дата</time>')
    for name, value in (("group", group), ("x", x), ("y", y)):
        if value is not None:
            parts.append(f'<span class="{name}"> {value} </span>')
    parts.append("</article>")
    return "".join(parts)


def page(*cards: str, outside: str = "") -> str:
    """Сторінка з контейнером main#measurements."""
    return (
        f"<html><body>{outside}<main id='measurements'>"
        f"{''.join(cards)}</main></body></html>"
    )


def raw_table(*rows: dict) -> pd.DataFrame:
    """Первинна таблиця з рядків-словників."""
    records = []
    for index, row in enumerate(rows, start=1):
        record = {
            "source_file": "page_1.html",
            "card_index": index,
            "record_id": f"T-{index}",
            "observed_at": "2026-10-19",
            "group": "group-1",
            "x": "1",
            "y": "1",
        }
        record.update(row)
        records.append(record)
    return pd.DataFrame(records)


# ---------- Розбір HTML ----------


def test_card_inside_container_is_parsed_outside_is_skipped():
    html = page(
        card("V14-001", x=" 34 ", y="3,00"),
        outside='<aside><span class="y">999999</span>Це не запис.</aside>'
        '<article class="measurement" data-id="OUT"></article>',
    )
    records = parse_page(html, "page_1.html")
    assert records == [
        {
            "source_file": "page_1.html",
            "card_index": 1,
            "record_id": "V14-001",
            "observed_at": "2026-10-19",
            "group": "group-1",
            "x": "34",
            "y": "3,00",
        }
    ]


def test_missing_fields_become_empty_strings():
    records = parse_page(page(card(date=None, y=None)), "p.html")
    assert records[0]["observed_at"] == ""
    assert records[0]["y"] == ""


@pytest.mark.parametrize(
    "html",
    ["<html><body><p>немає</p></body></html>", page()],
)
def test_bad_structure_raises(html):
    with pytest.raises(PageStructureError):
        parse_page(html, "p.html")


# ---------- Перевірка чисел ----------


@pytest.mark.parametrize(
    ("text", "expected"),
    [("1,50", 1.5), (" 30 ", 30.0), ("0", 0.0), ("2.25", 2.25)],
)
def test_parse_number_valid(text, expected):
    assert parse_number(text) == (expected, None)


@pytest.mark.parametrize("text", ["abc", "-1", "nan", "inf", "1,2,3", ""])
def test_parse_number_invalid(text):
    value, error = parse_number(text)
    assert value is None and error


# ---------- Очищення ----------


def test_decimal_comma_missing_y_kept_and_text_y_rejected():
    raw = raw_table(
        {"y": "12,5"},
        {"y": "—"},
        {"y": ""},
        {"y": "abc"},
    )
    result = clean_table(raw)
    assert result.clean["y"].iloc[0] == 12.5
    assert result.clean["y"].isna().tolist() == [False, True, True]
    assert result.rejected["record_id"].tolist() == ["T-4"]
    assert result.rejected["reason"].iloc[0].startswith("y:")
    assert result.quality == {
        "raw_count": 4,
        "rejected_count": 1,
        "duplicate_count": 0,
        "clean_count": 3,
        "missing_y_count": 2,
    }


@pytest.mark.parametrize(
    ("row", "reason_start"),
    [
        ({"record_id": "  "}, "порожній record_id"),
        ({"observed_at": "2026-02-30"}, "некоректна дата"),
        ({"observed_at": "2026-1-05"}, "некоректна дата"),
        ({"group": "group-5"}, "невідома група"),
        ({"x": ""}, "відсутнє значення x"),
        ({"x": "-1"}, "x: від'ємне"),
        ({"y": "inf"}, "y: NaN"),
    ],
)
def test_rejection_reasons(row, reason_start):
    result = clean_table(raw_table(row))
    assert result.clean.empty
    assert result.rejected["reason"].iloc[0].startswith(reason_start)


def test_first_valid_duplicate_is_kept():
    raw = raw_table(
        {"record_id": "D-1", "y": "5"},
        {"record_id": "D-1", "y": "7", "source_file": "page_2.html"},
        {"record_id": "D-2", "y": "1"},
    )
    result = clean_table(raw)
    assert result.clean["record_id"].tolist() == ["D-1", "D-2"]
    assert result.clean.loc[0, "y"] == 5.0
    assert result.clean.loc[0, "source_file"] == "page_1.html"
    assert result.quality["duplicate_count"] == 1


def test_rejected_row_does_not_hide_later_duplicate():
    raw = raw_table(
        {"record_id": "D-1", "y": "bad"},
        {"record_id": "D-1", "y": "3"},
    )
    result = clean_table(raw)
    assert result.quality["rejected_count"] == 1
    assert result.quality["duplicate_count"] == 0
    assert result.clean["y"].tolist() == [3.0]


# ---------- Контрольний приклад 6.2 ----------


@pytest.fixture
def control():
    """x = [1, 2, 3], y = [10, None, 30], одна група, T = 30."""
    raw = raw_table(
        {"x": "1", "y": "10"}, {"x": "2", "y": ""}, {"x": "3", "y": "30"}
    )
    return clean_table(raw)


def test_control_group_summary(control):
    summary = group_summary(control.clean, threshold=30)
    assert summary.to_dict("records") == [
        {
            "group": "group-1",
            "rows": 3,
            "known_y": 2,
            "missing_y": 1,
            "mean_y": 20.0,
            "median_y": 20.0,
            "above_count": 1,
        }
    ]


def test_control_numpy_and_correlation(control):
    numbers = numpy_summary(control.clean)
    assert numbers["mean_y"] == pytest.approx(20.0)
    assert numbers["std_y"] == pytest.approx(10.0)
    corr = correlations(control.clean)
    summary = build_summary(1, 30, control.quality, numbers, corr)
    assert summary == {
        "variant": 1,
        "threshold": 30,
        "quality": {
            "raw_count": 3,
            "rejected_count": 0,
            "duplicate_count": 0,
            "clean_count": 3,
            "missing_y_count": 1,
        },
        "numpy_summary": {"mean_y": 20.0, "std_y": 10.0},
        "correlation": {
            "overall": {"pairs": 2, "r": None, "status": "insufficient_data"},
            "by_group": {
                "group-1": {
                    "pairs": 2,
                    "r": None,
                    "status": "insufficient_data",
                }
            },
        },
    }
    json.dumps(summary, allow_nan=False)  # без NaN та нескінченностей


def test_group_without_known_y():
    result = clean_table(raw_table({"y": ""}, {"y": "—"}))
    summary = group_summary(result.clean, threshold=1)
    row = summary.iloc[0]
    assert math.isnan(row["mean_y"]) and math.isnan(row["median_y"])
    assert row["above_count"] == 0
    assert numpy_summary(result.clean) == {"mean_y": None, "std_y": None}


# ---------- Кореляція ----------


def test_perfect_negative_correlation():
    result = correlation(
        pd.Series([1.0, 2.0, 3.0]), pd.Series([3.0, 2.0, 1.0])
    )
    assert result["status"] == "ok"
    assert result["pairs"] == 3
    assert result["r"] == pytest.approx(-1.0)


def test_constant_input():
    result = correlation(
        pd.Series([5.0, 5.0, 5.0]), pd.Series([1.0, 2.0, 3.0])
    )
    assert result == {"pairs": 3, "r": None, "status": "constant_input"}


def test_pairs_are_taken_from_same_rows():
    x = pd.Series([1.0, None, 3.0, 4.0])
    y = pd.Series([2.0, 5.0, None, 8.0])
    assert correlation(x, y) == {
        "pairs": 2,
        "r": None,
        "status": "insufficient_data",
    }


# ---------- Повний запуск на даних варіанта 14 ----------


def test_variant_14_control_counts():
    result = clean_table(load_raw_table(DATA_DIR))
    assert result.quality == {
        "raw_count": 40,
        "rejected_count": 4,
        "duplicate_count": 2,
        "clean_count": 34,
        "missing_y_count": 2,
    }
    summary = group_summary(result.clean, threshold=30)
    assert summary["rows"].tolist() == [9, 9, 8, 8]
    assert summary["known_y"].tolist() == [8, 8, 8, 8]
    corr = correlations(result.clean)
    assert corr["overall"]["pairs"] == 32
    assert corr["by_group"]["group-4"]["status"] == "constant_input"


def test_cli_writes_four_files(tmp_path, capsys):
    out = tmp_path / "run"
    code = cli.main(["--input-dir", str(DATA_DIR), "--output-dir", str(out)])
    assert code == 0
    assert sorted(p.name for p in out.iterdir()) == [
        "clean.csv",
        "group_summary.csv",
        "rejected.csv",
        "summary.json",
    ]
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["variant"] == 14 and summary["threshold"] == 30
    assert "Готово" in capsys.readouterr().out


def test_cli_refuses_non_empty_output(tmp_path, capsys):
    (tmp_path / "old.txt").write_text("x", encoding="utf-8")
    code = cli.main(
        ["--input-dir", str(DATA_DIR), "--output-dir", str(tmp_path)]
    )
    assert code != 0
    assert "не порожній" in capsys.readouterr().err
    assert [p.name for p in tmp_path.iterdir()] == ["old.txt"]


def test_cli_missing_input(tmp_path, capsys):
    out = tmp_path / "run"
    code = cli.main(
        ["--input-dir", str(tmp_path / "nope"), "--output-dir", str(out)]
    )
    assert code != 0
    assert not out.exists()
    assert "файл не знайдено" in capsys.readouterr().err


def test_cli_bad_structure(tmp_path, capsys):
    source = tmp_path / "in"
    source.mkdir()
    for name in ("page_1.html", "page_2.html"):
        (source / name).write_text("<html></html>", encoding="utf-8")
    out = tmp_path / "run"
    code = cli.main(["--input-dir", str(source), "--output-dir", str(out)])
    assert code != 0
    assert not out.exists()
    assert "структура" in capsys.readouterr().err
