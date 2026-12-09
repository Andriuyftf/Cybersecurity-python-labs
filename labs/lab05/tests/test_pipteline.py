import pandas as pd
import pytest

from labs.lab05.analysis import analyze_data, clean_data, correlation
from labs.lab05.parsing import parse_page


def make_row(record_id, x, y):
    return {
        "source_file": "page_1.html",
        "card_index": 1,
        "record_id": record_id,
        "observed_at": "2026-10-19",
        "group": "group-1",
        "x": x,
        "y": y,
    }


def test_parsing():
    card = """<article class="measurement featured" data-id="V13-001">
        <h2>Спостереження <span>1</span></h2>
        <time datetime="2026-10-19">Дата</time>
        <span class="group"> group-1 </span>
        <span class="x"> 0 </span><span class="y"> 20,00 </span>
    </article>"""
    html = f'<main id="measurements">{card}</main>{card}'
    assert parse_page(html, "page_1.html") == [make_row("V13-001", "0", "20,00")]


def test_cleaning():
    raw = pd.DataFrame(
        [
            make_row("a", "1,5", "20,5"),
            make_row("b", "2", "—"),
            make_row("c", "3", "abc"),
        ]
    )
    clean, rejected, _ = clean_data(raw)
    assert clean["record_id"].tolist() == ["a", "b"]
    assert clean.iloc[0]["x"] == pytest.approx(1.5)
    assert clean.iloc[0]["y"] == pytest.approx(20.5)
    assert pd.isna(clean.iloc[1]["y"])
    assert rejected["record_id"].tolist() == ["c"]


def test_duplicates():
    raw = pd.DataFrame(
        [
            make_row("a", "1", "abc"),
            make_row("a", "2", "20"),
            make_row("a", "3", "30"),
        ]
    )
    clean, _, quality = clean_data(raw)
    assert len(clean) == 1
    assert clean.iloc[0]["x"] == 2
    assert quality["duplicate_count"] == 1


def test_control_example():
    raw = pd.DataFrame(
        [
            make_row("a", "1", "10"),
            make_row("b", "2", ""),
            make_row("c", "3", "30"),
        ]
    )
    clean, _, quality = clean_data(raw)
    groups, summary = analyze_data(clean, quality, threshold=30)
    assert groups.to_dict("records") == [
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
    assert summary["numpy_summary"]["mean_y"] == pytest.approx(20)
    assert summary["numpy_summary"]["std_y"] == pytest.approx(10)
    expected = {"pairs": 2, "r": None, "status": "insufficient_data"}
    assert summary["correlation"]["overall"] == expected
    assert summary["correlation"]["by_group"] == {"group-1": expected}


def test_negative_correlation():
    result = correlation(pd.DataFrame({"x": [1, 2, 3], "y": [3, 2, 1]}))
    assert result["r"] == pytest.approx(-1)