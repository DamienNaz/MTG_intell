
import requests
import json
import gzip

from pathlib import Path
from collections import Counter

BASE_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BASE_DIR / "data" / "raw"

RAW_DIR.mkdir(parents=True, exist_ok=True)

BULK_URL = "https://api.scryfall.com/bulk-data"

HEADERS = {
    "User-Agent": "MTGMarketIntelligence/1.0",
    "Accept": "application/json"
}


def download_scryfall():

    print("Getting Scryfall download URL...")

    response = requests.get(
        BULK_URL,
        headers=HEADERS,
        timeout=30
    )

    response.raise_for_status()

    datasets = response.json()["data"]

    metadata = next(
        item for item in datasets
        if item["type"] == "default_cards"
    )

    print(f"Dataset: {metadata['name']}")
    print(f"Updated at: {metadata['updated_at']}")

    download_url = metadata.get("jsonl_download_uri")

    if not download_url:
        raise RuntimeError(
            f"Download URL not found: {metadata}"
        )

    print(f"Download URL: {download_url}")

    file_path = RAW_DIR / "scryfall.jsonl.gz"

    print("Downloading Scryfall dataset...")

    with requests.get(
        download_url,
        headers=HEADERS,
        stream=True,
        timeout=180
    ) as response:

        response.raise_for_status()

        with open(file_path, "wb") as file:

            for chunk in response.iter_content(
                chunk_size=1024 * 1024
            ):
                if chunk:
                    file.write(chunk)

    size_mb = file_path.stat().st_size / 1024**2

    print(f"Downloaded: {size_mb:.2f} MB")

    return file_path


def extract_metadata(file_path):

    cards = []
    promo_types = Counter()
    star_trek_sets = Counter()

    total = 0

    print("Extracting metadata...")

    with gzip.open(
        file_path,
        "rt",
        encoding="utf-8"
    ) as file:

        for line in file:

            if not line.strip():
                continue

            card = json.loads(line)

            total += 1

            cardmarket_id = card.get("cardmarket_id")

            if not cardmarket_id:
                continue

            promos = card.get("promo_types", [])
            set_name = card.get("set_name", "")

            promo_types.update(promos)

            if "star trek" in set_name.lower():
                star_trek_sets[set_name] += 1

            cards.append({
                "cardmarket_id": cardmarket_id,
                "scryfall_id": card.get("id"),
                "oracle_id": card.get("oracle_id"),
                "name": card.get("name"),
                "set": card.get("set"),
                "set_name": set_name,
                "collector_number": card.get(
                    "collector_number"
                ),
                "rarity": card.get("rarity"),
                "edhrec_rank": card.get("edhrec_rank"),
                "released_at": card.get("released_at"),
                "promo_types": promos,
                "finishes": card.get("finishes", []),
                "reserved": card.get("reserved", False),
                "full_art": card.get("full_art", False),
                "border_color": card.get("border_color"),
                "image_uri": card.get(
                    "image_uris", {}
                ).get("normal")
            })

            if total % 10000 == 0:
                print(f"Processed: {total:,} cards")

    output_path = RAW_DIR / "scryfall_metadata.json"

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            cards,
            file,
            ensure_ascii=False
        )

    print("\n" + "=" * 50)
    print("SCRYFALL EXTRACTION RESULTS")
    print("=" * 50)

    print(f"Total Scryfall records: {total:,}")
    print(f"Records with Cardmarket ID: {len(cards):,}")

    print("\nPromo types:")

    for name, count in promo_types.most_common():
        print(f"  {name}: {count:,}")

    print("\nStar Trek sets:")

    for name, count in star_trek_sets.items():
        print(f"  {name}: {count:,}")

    print("\nSample record:")

    if cards:
        print(json.dumps(cards[0], indent=4))

    print(f"\nSaved: {output_path.name}")
    print("Extraction completed!")


def main():

    print("=" * 50)
    print("SCRYFALL DATA EXTRACTION - V2")
    print("=" * 50)

    file_path = download_scryfall()
    extract_metadata(file_path)


if __name__ == "__main__":
    main()
