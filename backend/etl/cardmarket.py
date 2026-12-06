
import requests
import json
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = BASE_DIR / "data" / "raw"

RAW_DIR.mkdir(parents=True, exist_ok=True)

URLS = {
    "products": (
        "https://downloads.s3.cardmarket.com/"
        "productCatalog/productList/products_singles_1.json"
    ),
    "prices": (
        "https://downloads.s3.cardmarket.com/"
        "productCatalog/priceGuide/price_guide_1.json"
    )
}


def download_json(name, url):

    print(f"Downloading {name}...")

    response = requests.get(url, timeout=120)
    response.raise_for_status()

    data = response.json()

    file_path = RAW_DIR / f"{name}.json"

    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False)

    size_mb = file_path.stat().st_size / 1024**2

    print(f"Saved: {file_path.name}")
    print(f"Size: {size_mb:.2f} MB")

    return data


def main():

    print("=" * 50)
    print("CARDMARKET DATA EXTRACTION")
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 50)

    for name, url in URLS.items():
        data = download_json(name, url)

        print(f"JSON keys: {list(data.keys())}")

        for key, value in data.items():
            if isinstance(value, list):
                print(f"Total records: {len(value):,}")

                if value:
                    print("Sample record:")
                    print(json.dumps(
                        value[0],
                        indent=4,
                        ensure_ascii=False
                    ))

        print("-" * 50)

    print("Extraction completed!")


if __name__ == "__main__":
    main()
