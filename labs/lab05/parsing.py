from bs4 import BeautifulSoup


def parse_page(html, source_file):
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("main#measurements article.measurement")
    if not cards:
        raise ValueError(f"{source_file}: немає контейнера або карток.")

    records = []
    for index, card in enumerate(cards, start=1):
        time = card.select_one("time")
        record = {
            "source_file": source_file,
            "card_index": index,
            "record_id": card.get("data-id", ""),
            "observed_at": time.get("datetime", "") if time is not None else "",
        }
        for field in ("group", "x", "y"):
            element = card.select_one(f".{field}")
            record[field] = (
                element.get_text(" ", strip=True) if element is not None else ""
            )
        records.append(record)
    return records