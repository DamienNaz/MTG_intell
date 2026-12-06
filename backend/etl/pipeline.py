
import subprocess
import sys
import time

from pathlib import Path
from datetime import datetime

ETL_DIR = Path(__file__).resolve().parent


def run_step(name, filename):

    print("\n" + "=" * 60)
    print(f"STEP: {name}")
    print("=" * 60)

    start = time.time()

    subprocess.run(
        [
            sys.executable,
            str(ETL_DIR / filename)
        ],
        check=True
    )

    elapsed = time.time() - start

    print(f"\nCompleted in {elapsed:.2f} seconds")


def main():

    start = time.time()

    print("=" * 60)
    print("MTG MARKET INTELLIGENCE - DAILY PIPELINE")
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 60)

    run_step(
        "Download Cardmarket data",
        "cardmarket.py"
    )

    # Only download Scryfall if metadata
    # does not exist or is older than 7 days

    metadata_path = (
        ETL_DIR.parents[1]
        / "data"
        / "raw"
        / "scryfall_metadata.json"
    )

    refresh_scryfall = (
        not metadata_path.exists()
        or time.time() - metadata_path.stat().st_mtime
        > 7 * 24 * 60 * 60
    )

    if refresh_scryfall:

        run_step(
            "Download Scryfall metadata",
            "scryfall.py"
        )

    else:

        print("\nUsing existing Scryfall metadata.")

    run_step(
        "Merge and filter products",
        "filters.py"
    )

    run_step(
        "Load MongoDB",
        "mongodb.py"
    )

    elapsed = time.time() - start

    print("\n" + "=" * 60)
    print("PIPELINE COMPLETED SUCCESSFULLY")
    print(f"Total duration: {elapsed / 60:.2f} minutes")
    print("=" * 60)


if __name__ == "__main__":

    try:
        main()

    except subprocess.CalledProcessError as error:

        print(f"\nPipeline failed: {error}")
        sys.exit(1)
