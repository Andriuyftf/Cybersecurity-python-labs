import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from labs.lab05.analysis import THRESHOLD, analyze_data, clean_data
from labs.lab05.parsing import parse_page


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    try:
        if args.output_dir.exists() and (
            not args.output_dir.is_dir() or any(args.output_dir.iterdir())
        ):
            raise ValueError(f"Потрібен новий або порожній каталог: {args.output_dir}")

        records = []
        for name in ("page_1.html", "page_2.html"):
            path = args.input_dir / name
            try:
                html = path.read_text(encoding="utf-8")
            except UnicodeError:
                raise ValueError(f"Файл має неправильний UTF-8: {path}") from None
            records.extend(parse_page(html, name))

        raw = pd.DataFrame(records)
        clean, rejected, quality = clean_data(raw)
        groups, summary = analyze_data(clean, quality, THRESHOLD)
        summary_text = json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False)
    except (OSError, ValueError) as error:
        print(f"Помилка ({args.input_dir}): {error}", file=sys.stderr)
        return 1

    try:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for name, table in (
            ("clean.csv", clean),
            ("rejected.csv", rejected),
            ("group_summary.csv", groups),
        ):
            table.to_csv(args.output_dir / name, index=False, encoding="utf-8")
        (args.output_dir / "summary.json").write_text(summary_text, encoding="utf-8")
    except (OSError, ValueError) as error:
        print(
            f"Помилка запису ({args.output_dir}), результат неповний: {error}",
            file=sys.stderr,
        )
        return 1

    print(f"Успішно створено чотири файли в {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())