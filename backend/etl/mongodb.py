
import json
import sys
import math

from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pymongo import UpdateOne


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = BASE_DIR / "backend"

sys.path.insert(0, str(BACKEND_DIR))

from database import client, db

PROCESSED_DIR = BASE_DIR / "data" / "processed"
RAW_DIR = BASE_DIR / "data" / "raw"

INPUT_FILE = PROCESSED_DIR / "selected_cards.json"

BATCH_SIZE = 1000

PRICE_FIELDS = [
    "avg",
    "low",
    "trend",
    "avg1",
    "avg7",
    "avg30",
    "avg-foil",
    "low-foil",
    "trend-foil",
    "avg1-foil",
    "avg7-foil",
    "avg30-foil"
]


# ============================================================
# LOAD SELECTED CARDS
# ============================================================

def load_cards():

    print("Loading selected cards...")

    with open(
        INPUT_FILE,
        encoding="utf-8"
    ) as file:

        cards = json.load(file)

    if not cards:
        raise ValueError("Selected catalogue is empty.")

    print(f"Products loaded: {len(cards):,}")

    return cards


# ============================================================
# SNAPSHOT DATE
# ============================================================

def get_snapshot_date():

    with open(
        RAW_DIR / "prices.json",
        encoding="utf-8"
    ) as file:

        metadata = json.load(file)

    created_at = metadata.get("createdAt")

    if not created_at:
        raise ValueError(
            "Price guide creation date not found."
        )

    source_date = datetime.fromisoformat(
        created_at.replace("Z", "+00:00")
    )

    if source_date.tzinfo is None:
        source_date = source_date.replace(
            tzinfo=timezone.utc
        )

    source_date = source_date.astimezone(
        timezone.utc
    )

    return source_date.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )


# ============================================================
# PRICE CONVERSION
# ============================================================

def to_cents(value):

    if value is None:
        return None

    try:

        if not math.isfinite(float(value)):
            return None

        return int(
            (Decimal(str(value)) * 100).quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP
            )
        )

    except (ValueError, TypeError, ArithmeticError):

        return None


# ============================================================
# BULK WRITE
# ============================================================

def execute_batches(collection, operations):

    total_inserted = 0
    total_modified = 0

    total = len(operations)

    for start in range(0, total, BATCH_SIZE):

        batch = operations[
            start:start + BATCH_SIZE
        ]

        result = collection.bulk_write(
            batch,
            ordered=False
        )

        total_inserted += result.upserted_count
        total_modified += result.modified_count

        processed = min(
            start + BATCH_SIZE,
            total
        )

        print(
            f"{collection.name}: "
            f"{processed:,}/{total:,}",
            end="\r"
        )

    print()

    print(
        f"{collection.name} | "
        f"Inserted: {total_inserted:,} | "
        f"Modified: {total_modified:,}"
    )

    return {
        "inserted": total_inserted,
        "modified": total_modified
    }


# ============================================================
# PRODUCTS
# ============================================================

def load_products(cards):

    print("\nLoading product metadata...")

    operations = []

    for card in cards:

        product = {
            key: value
            for key, value in card.items()
            if key not in PRICE_FIELDS
        }

        product["idProduct"] = int(
            card["idProduct"]
        )

        operations.append(
            UpdateOne(
                {
                    "idProduct": product["idProduct"]
                },
                {
                    "$set": product
                },
                upsert=True
            )
        )

    return execute_batches(
        db.products,
        operations
    )


# ============================================================
# CURRENT PRICES
# ============================================================

def load_current_prices(cards, snapshot_date):

    print("\nLoading current prices...")

    operations = []

    for card in cards:

        product_id = int(
            card["idProduct"]
        )

        document = {
            "idProduct": product_id,
            "date": snapshot_date
        }

        for field in PRICE_FIELDS:

            document[field] = card.get(field)

        operations.append(
            UpdateOne(
                {
                    "idProduct": product_id
                },
                {
                    "$set": document
                },
                upsert=True
            )
        )

    return execute_batches(
        db.current_prices,
        operations
    )


# ============================================================
# HISTORICAL PRICES
# ============================================================

def load_price_history(cards, snapshot_date):

    print("\nLoading historical prices...")

    operations = []

    for card in cards:

        product_id = int(
            card["idProduct"]
        )

        document = {
            "p": product_id,
            "d": snapshot_date,
            "t": to_cents(card.get("trend")),
            "l": to_cents(card.get("low")),
            "tf": to_cents(card.get("trend-foil")),
            "lf": to_cents(card.get("low-foil"))
        }

        operations.append(
            UpdateOne(
                {
                    "p": product_id,
                    "d": snapshot_date
                },
                {
                    "$set": document
                },
                upsert=True
            )
        )

    return execute_batches(
        db.price_history,
        operations
    )


# ============================================================
# ETL LOGS
# ============================================================

def save_log(
    snapshot_date,
    total_products,
    status,
    results=None,
    error=None
):

    document = {
        "created_at": datetime.now(timezone.utc),
        "snapshot_date": snapshot_date,
        "total_products": total_products,
        "status": status,
        "results": results,
        "error": error
    }

    db.etl_logs.insert_one(document)


# ============================================================
# DATABASE STATISTICS
# ============================================================

def show_database_stats():

    print("\n" + "=" * 60)
    print("DATABASE STATISTICS")
    print("=" * 60)

    collections = [
        "products",
        "current_prices",
        "price_history",
        "etl_logs"
    ]

    for name in collections:

        count = db[name].count_documents({})

        print(f"{name:25}: {count:,}")

    try:

        stats = db.command("dbStats")

        data_size = stats.get("dataSize", 0)
        storage_size = stats.get("storageSize", 0)
        index_size = stats.get("indexSize", 0)

        total_size = storage_size + index_size

        print("\nSTORAGE")

        print(
            f"Logical data size: "
            f"{data_size / 1024**2:.2f} MB"
        )

        print(
            f"Allocated storage: "
            f"{storage_size / 1024**2:.2f} MB"
        )

        print(
            f"Indexes: "
            f"{index_size / 1024**2:.2f} MB"
        )

        print(
            f"Storage + indexes: "
            f"{total_size / 1024**2:.2f} MB"
        )

    except Exception as error:

        print(
            f"Storage statistics unavailable: {error}"
        )


# ============================================================
# MAIN PIPELINE
# ============================================================

def main():

    print("=" * 60)
    print("MTG MARKET INTELLIGENCE - MONGODB LOADER")
    print("=" * 60)

    snapshot_date = None
    cards = []
    results = {}

    try:

        client.admin.command("ping")

        print("MongoDB connected successfully!")

        cards = load_cards()

        snapshot_date = get_snapshot_date()

        print(
            f"Price guide date: "
            f"{snapshot_date:%Y-%m-%d}"
        )

        results["products"] = load_products(
            cards
        )

        results["current_prices"] = (
            load_current_prices(
                cards,
                snapshot_date
            )
        )

        results["price_history"] = (
            load_price_history(
                cards,
                snapshot_date
            )
        )

        save_log(
            snapshot_date=snapshot_date,
            total_products=len(cards),
            status="success",
            results=results
        )

        show_database_stats()

        print("\n" + "=" * 60)
        print("Import completed successfully!")
        print("=" * 60)

    except Exception as error:

        print(f"\nImport failed: {error}")

        try:

            save_log(
                snapshot_date=snapshot_date,
                total_products=len(cards),
                status="failed",
                results=results,
                error=str(error)
            )

        except Exception:
            pass

        raise

    finally:

        client.close()


if __name__ == "__main__":
    main()
