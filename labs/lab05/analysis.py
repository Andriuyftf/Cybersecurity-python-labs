from datetime import date

import numpy as np
import pandas as pd
from scipy.stats import pearsonr

from shared.student import VARIANT_NUMBER

THRESHOLD = 400


def parse_date(value):
    try:
        result = date.fromisoformat(value)
    except ValueError:
        return None
    return result if result.isoformat() == value else None


def clean_data(raw):
    data = raw.copy()
    data["record_id"] = data["record_id"].str.strip()
    data["group"] = data["group"].str.strip()
    dates = data["observed_at"].map(parse_date)
    x_text = data["x"].str.strip().str.replace(",", ".", regex=False)
    y_text = data["y"].str.strip().str.replace(",", ".", regex=False)
    missing_y = y_text.isin(["", "—"])
    x = pd.to_numeric(x_text, errors="coerce")
    y = pd.to_numeric(y_text, errors="coerce")

    reason = pd.Series("", index=data.index)
    checks = [
        (data["record_id"].eq(""), "Порожній record_id"),
        (dates.isna(), "Некоректна дата: потрібна YYYY-MM-DD"),
        (
            ~data["group"].isin(["group-1", "group-2", "group-3", "group-4"]),
            "Некоректна група",
        ),
        (~np.isfinite(x) | x.lt(0), "x має бути скінченним невід’ємним числом"),
        (
            ~missing_y & (~np.isfinite(y) | y.lt(0)),
            "y має бути скінченним невід’ємним числом або пропуском",
        ),
    ]
    for invalid, message in checks:
        reason.loc[reason.eq("") & invalid] = message

    rejected = raw.loc[reason.ne("")].copy()
    rejected["reason"] = reason.loc[reason.ne("")]
    data["observed_at"] = dates
    data["x"] = x
    data["y"] = y
    valid = data.loc[reason.eq("")]
    clean = valid.drop_duplicates(subset="record_id", keep="first").copy()

    quality = {
        "raw_count": len(raw),
        "rejected_count": len(rejected),
        "duplicate_count": len(valid) - len(clean),
        "clean_count": len(clean),
        "missing_y_count": int(clean["y"].isna().sum()),
    }
    if quality["raw_count"] != (
        quality["rejected_count"] + quality["duplicate_count"] + quality["clean_count"]
    ):
        raise ValueError("Не збігаються показники якості.")
    if clean.empty:
        raise ValueError("Після очищення немає придатних рядків.")
    return clean, rejected, quality


def correlation(data):
    pairs = data.loc[data[["x", "y"]].notna().all(axis=1), ["x", "y"]]
    count = len(pairs)
    if count < 3:
        return {"pairs": count, "r": None, "status": "insufficient_data"}
    if pairs["x"].nunique() == 1 or pairs["y"].nunique() == 1:
        return {"pairs": count, "r": None, "status": "constant_input"}
    r = float(pearsonr(pairs["x"], pairs["y"]).statistic)
    if not np.isfinite(r):
        raise ValueError("Помилка обчислення кореляції: коефіцієнт не є скінченним.")
    return {"pairs": count, "r": r, "status": "ok"}


def analyze_data(clean, quality, threshold):
    grouped = clean.assign(above=clean["y"].ge(threshold)).groupby("group", sort=True)
    groups = grouped.agg(
        rows=("y", "size"),
        known_y=("y", "count"),
        mean_y=("y", "mean"),
        median_y=("y", "median"),
        above_count=("above", "sum"),
    )
    groups["missing_y"] = groups["rows"] - groups["known_y"]
    groups = groups.reset_index()[
        ["group", "rows", "known_y", "missing_y", "mean_y", "median_y", "above_count"]
    ]

    values = clean["y"].dropna().to_numpy(dtype=float)
    mean_y = std_y = None
    if values.size:
        if not np.isfinite(values).all():
            raise ValueError("Масив y містить нескінченне або невизначене число.")
        with np.errstate(over="ignore", invalid="ignore"):
            mean_y = float(np.mean(values))
            std_y = float(np.std(values, ddof=0))
        if not np.isfinite([mean_y, std_y]).all():
            raise ValueError(
                "Помилка обчислення середнього або стандартного відхилення."
            )

    summary = {
        "variant": VARIANT_NUMBER,
        "threshold": threshold,
        "quality": quality,
        "numpy_summary": {"mean_y": mean_y, "std_y": std_y},
        "correlation": {
            "overall": correlation(clean),
            "by_group": {
                group: correlation(part)
                for group, part in clean.groupby("group", sort=True)
            },
        },
    }
    return groups, summary