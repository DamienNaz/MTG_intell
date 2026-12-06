
import sys

from pathlib import Path
from pymongo import ASCENDING

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from database import client, db


RETENTION_DAYS = 90

TTL_SECONDS = RETENTION_DAYS * 24 * 60 * 60


def setup_indexes():

    print("Creating MongoDB indexes...")

    # Products
    db.products.create_index(
        "idProduct",
        unique=True
    )

    # Current prices
    db.current_prices.create_index(
        "idProduct",
        unique=True
    )

    # Historical prices
    # Prevent duplicate daily records

    db.price_history.create_index(
        [
            ("p", ASCENDING),
            ("d", ASCENDING)
        ],
        unique=True
    )

    # Automatically delete prices after 90 days

    db.price_history.create_index(
        "d",
        expireAfterSeconds=TTL_SECONDS,
        name="price_history_ttl_90_days"
    )

    # Automatically delete old ETL logs

    db.etl_logs.create_index(
        "created_at",
        expireAfterSeconds=TTL_SECONDS,
        name="etl_logs_ttl_90_days"
    )

    print("Indexes created successfully!")
    print(f"Retention period: {RETENTION_DAYS} days")
    print(f"TTL seconds: {TTL_SECONDS}")


if __name__ == "__main__":

    try:
        setup_indexes()

    finally:
        client.close()
