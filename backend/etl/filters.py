
import json
import re
import pandas as pd

from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

TOP_N = 6000


# ============================================================
# LOAD DATA
# ============================================================

def load_data():

    print("Loading Cardmarket products...")

    with open(
        RAW_DIR / "products.json",
        encoding="utf-8"
    ) as file:
        products = pd.DataFrame(
            json.load(file)["products"]
        )

    print("Loading Cardmarket prices...")

    with open(
        RAW_DIR / "prices.json",
        encoding="utf-8"
    ) as file:
        prices = pd.DataFrame(
            json.load(file)["priceGuides"]
        )

    print("Loading Scryfall metadata...")

    with open(
        RAW_DIR / "scryfall_metadata.json",
        encoding="utf-8"
    ) as file:
        scryfall = pd.DataFrame(json.load(file))

    return products, prices, scryfall


# ============================================================
# MERGE DATASETS
# ============================================================

def merge_data(products, prices, scryfall):

    print("\nMerging datasets...")

    products = products.rename(
        columns={"name": "cardmarket_name"}
    )

    products = products.drop_duplicates("idProduct")

    prices = prices.drop(
        columns=["idCategory"],
        errors="ignore"
    )

    prices = prices.drop_duplicates("idProduct")

    scryfall = scryfall.rename(
        columns={"cardmarket_id": "idProduct"}
    )

    scryfall = scryfall.drop_duplicates("idProduct")

    df = products.merge(
        prices,
        on="idProduct",
        how="left"
    )

    df = df.merge(
        scryfall,
        on="idProduct",
        how="left"
    )

    df["name"] = df["name"].fillna(
        df["cardmarket_name"]
    )

    df["edhrec_rank"] = pd.to_numeric(
        df["edhrec_rank"],
        errors="coerce"
    )

    print(f"Total products: {len(df):,}")

    matched = df["scryfall_id"].notna().sum()

    print(f"Scryfall matches: {matched:,}")

    if len(df) > 0:
        print(
            f"Match rate: {matched / len(df):.2%}"
        )

    return df


# ============================================================
# SURGE FOIL IDENTIFICATION
# ============================================================

def is_surge_foil(row):

    promos = row.get("promo_types")

    if not isinstance(promos, list):
        promos = []

    tags = [
        re.sub(r"[^a-z]", "", str(x).lower())
        for x in promos
    ]

    name = str(
        row["cardmarket_name"]
    ).lower()

    return (
        "surgefoil" in tags
        or "surge foil" in name
        or "surgefoil" in name
    )


# ============================================================
# TOP 6000 MOST POPULAR CARDS
# ============================================================

def select_popular_cards(df):

    print("Selecting Top 6000 popular cards...")

    popular = df[
        df["edhrec_rank"].notna()
        & df["oracle_id"].notna()
    ].copy()

    popular["sort_price"] = pd.to_numeric(
        popular["trend"],
        errors="coerce"
    )

    popular.loc[
        popular["sort_price"] <= 0,
        "sort_price"
    ] = float("inf")

    popular["sort_price"] = (
        popular["sort_price"]
        .fillna(float("inf"))
    )

    popular = popular.sort_values(
        [
            "edhrec_rank",
            "sort_price",
            "idProduct"
        ]
    )

    top_cards = (
        popular
        .drop_duplicates("oracle_id")
        .head(TOP_N)
    )

    df["is_top_6000"] = df["idProduct"].isin(
        top_cards["idProduct"]
    )

    print(
        f"Popular cards selected: "
        f"{df['is_top_6000'].sum():,}"
    )

    return df


# ============================================================
# CARDMARKET VARIANTS
# ============================================================

def identify_variants(df):

    print("Identifying Cardmarket variants...")

    group_columns = [
        "idExpansion",
        "idMetacard"
    ]

    # Exclude invalid metacard identifiers

    valid_groups = (
        df["idMetacard"].notna()
        & df["idMetacard"].gt(0)
        & df["idExpansion"].notna()
        & df["idExpansion"].gt(0)
    )

    df["variant_count"] = 1

    # Count distinct products sharing
    # the same expansion and metacard

    df.loc[valid_groups, "variant_count"] = (
        df.loc[valid_groups]
        .groupby(group_columns)["idProduct"]
        .transform("nunique")
    )

    df["variant_count"] = (
        df["variant_count"].astype(int)
    )

    # Any group containing multiple versions

    df["is_variant"] = (
        df["variant_count"] > 1
    )

    # Explicit version identification
    # Examples:
    # Smaug the Magnificent (V.3)
    # Sol Ring (V.2)
    # Lightning Greaves (V.4)

    for version in [2, 3, 4]:

        pattern = (
            rf"\bv(?:ersion)?\.?\s*"
            rf"{version}\b"
        )

        df[f"is_v{version}"] = (
            df["cardmarket_name"]
            .str.contains(
                pattern,
                case=False,
                regex=True,
                na=False
            )
        )

    print(
        f"Products with multiple variants: "
        f"{df['is_variant'].sum():,}"
    )

    variant_groups = (
        df[df["is_variant"]]
        .groupby(group_columns)
        .ngroups
    )

    print(
        f"Distinct variant groups: "
        f"{variant_groups:,}"
    )

    return df


# ============================================================
# STAR TREK IDENTIFICATION
# ============================================================

def identify_star_trek(df):

    print("Identifying Star Trek products...")

    # Identify products through Scryfall set names

    star_trek_sets = df["set_name"].str.contains(
        "star trek",
        case=False,
        na=False
    )

    # Identify products directly through names

    star_trek_names = (
        df["cardmarket_name"].str.contains(
            "star trek",
            case=False,
            na=False
        )
    )

    # Identify Cardmarket expansion IDs
    # associated with Star Trek sets

    star_trek_expansion_ids = (
        df.loc[
            star_trek_sets,
            "idExpansion"
        ]
        .dropna()
        .unique()
    )

    # Include other products from these expansions,
    # even when there is no Scryfall match

    star_trek_expansions = df["idExpansion"].isin(
        star_trek_expansion_ids
    )

    df["is_star_trek"] = (
        star_trek_sets
        | star_trek_names
        | star_trek_expansions
    )

    print(
        f"Star Trek expansion IDs: "
        f"{list(star_trek_expansion_ids)}"
    )

    print(
        f"Star Trek products: "
        f"{df['is_star_trek'].sum():,}"
    )

    return df


# ============================================================
# APPLY ALL FILTERS
# ============================================================

def apply_filters(df):

    print("\nApplying selection criteria...")

    df = df.copy()

    # TOP 6000

    df = select_popular_cards(df)

    # SURGE FOIL

    print("Identifying Surge Foil cards...")

    df["is_surge_foil"] = df.apply(
        is_surge_foil,
        axis=1
    )

    print(
        f"Surge Foil products: "
        f"{df['is_surge_foil'].sum():,}"
    )

    # CARDMARKET VARIANTS

    df = identify_variants(df)

    # STAR TREK

    df = identify_star_trek(df)

    # FINAL SELECTION

    flags = [
        "is_top_6000",
        "is_surge_foil",
        "is_variant",
        "is_v2",
        "is_v3",
        "is_v4",
        "is_star_trek"
    ]

    selected = df[
        df[flags].any(axis=1)
    ].copy()

    # Remove duplicate products

    selected = selected.drop_duplicates(
        "idProduct"
    )

    selected = selected.drop(
        columns=["sort_price"],
        errors="ignore"
    )

    # Count how many selection criteria
    # each product satisfies

    selected["selection_count"] = (
        selected[flags].sum(axis=1)
    )

    # Stable product ordering

    selected = selected.sort_values(
        "idProduct"
    ).reset_index(drop=True)

    return selected, flags


# ============================================================
# EXPORT DATA
# ============================================================

def export_data(selected):

    print("\nExporting selected products...")

    json_path = (
        PROCESSED_DIR / "selected_cards.json"
    )

    csv_path = (
        PROCESSED_DIR / "selected_cards.csv"
    )

    selected.to_json(
        json_path,
        orient="records",
        force_ascii=False,
        indent=2
    )

    selected.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig",
        sep=";"
    )

    print("\nFiles exported:")

    for path in [json_path, csv_path]:

        size = path.stat().st_size / 1024**2

        print(
            f"{path.name}: {size:.2f} MB"
        )


# ============================================================
# SHOW RESULTS
# ============================================================

def show_results(df, selected, flags):

    print("\n" + "=" * 60)
    print("CARD SELECTION RESULTS")
    print("=" * 60)

    for flag in flags:

        count = selected[flag].sum()

        print(f"{flag:25}: {count:,}")

    print("-" * 60)

    print(
        f"Original catalogue: {len(df):,}"
    )

    print(
        f"Selected products: {len(selected):,}"
    )

    if len(df) > 0:

        reduction = (
            1 - len(selected) / len(df)
        )

        print(f"Data reduction: {reduction:.2%}")

    # --------------------------------------------------------
    # STAR TREK
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("STAR TREK SETS")
    print("=" * 60)

    trek = selected[selected["is_star_trek"]]

    print(
        trek["set_name"].value_counts(
            dropna=False
        ).to_string()
    )

    # --------------------------------------------------------
    # SURGE FOIL
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("SURGE FOIL SAMPLE")
    print("=" * 60)

    surge = selected[
        selected["is_surge_foil"]
    ]

    print(
        surge[
            [
                "idProduct",
                "cardmarket_name",
                "set_name",
                "trend-foil"
            ]
        ].head(10).to_string(index=False)
    )

    # --------------------------------------------------------
    # VARIANT DISTRIBUTION
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("VARIANT DISTRIBUTION")
    print("=" * 60)

    variants = selected[
        selected["is_variant"]
    ]

    variant_groups = (
        variants[
            [
                "idExpansion",
                "idMetacard",
                "variant_count"
            ]
        ]
        .drop_duplicates(
            ["idExpansion", "idMetacard"]
        )
    )

    distribution = (
        variant_groups["variant_count"]
        .value_counts()
        .sort_index()
    )

    for count, total in distribution.items():

        print(
            f"{count} versions: "
            f"{total:,} groups"
        )

    # --------------------------------------------------------
    # VARIANT SAMPLE
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("CARDS WITH MULTIPLE VARIANTS")
    print("=" * 60)

    variant_sample = variants.sort_values(
        [
            "variant_count",
            "idMetacard",
            "idProduct"
        ],
        ascending=[False, True, True]
    )

    print(
        variant_sample[
            [
                "idProduct",
                "cardmarket_name",
                "idExpansion",
                "idMetacard",
                "set_name",
                "collector_number",
                "variant_count",
                "trend",
                "trend-foil"
            ]
        ].head(30).to_string(index=False)
    )

    # --------------------------------------------------------
    # SMAUG DIAGNOSTIC
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("SMAUG THE MAGNIFICENT - DIAGNOSTIC")
    print("=" * 60)

    smaug = selected[
        selected["cardmarket_name"].str.contains(
            "Smaug the Magnificent",
            case=False,
            regex=False,
            na=False
        )
    ]

    print(
        smaug[
            [
                "idProduct",
                "cardmarket_name",
                "idExpansion",
                "idMetacard",
                "set_name",
                "collector_number",
                "variant_count",
                "is_variant",
                "is_surge_foil",
                "trend",
                "trend-foil"
            ]
        ].to_string(index=False)
    )

    # --------------------------------------------------------
    # TOP POPULAR CARDS
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("TOP 10 POPULAR CARDS")
    print("=" * 60)

    top = selected[
        selected["is_top_6000"]
    ].sort_values("edhrec_rank")

    print(
        top[
            [
                "cardmarket_name",
                "set_name",
                "edhrec_rank",
                "trend"
            ]
        ].head(10).to_string(index=False)
    )

    # --------------------------------------------------------
    # DATA QUALITY
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("DATA QUALITY")
    print("=" * 60)

    missing_prices = (
        selected["trend"].isna()
        & selected["trend-foil"].isna()
    )

    missing_scryfall = (
        selected["scryfall_id"].isna()
    )

    duplicates = (
        selected["idProduct"].duplicated().sum()
    )

    print(
        "Products without price trends:",
        missing_prices.sum()
    )

    print(
        "Products without Scryfall metadata:",
        missing_scryfall.sum()
    )

    print(
        "Duplicate product IDs:",
        duplicates
    )

    print(
        "Products matching multiple criteria:",
        (selected["selection_count"] > 1).sum()
    )


# ============================================================
# MAIN PIPELINE
# ============================================================

def main():

    print("=" * 60)
    print("MTG MARKET INTELLIGENCE - FILTERS V2")
    print("=" * 60)

    products, prices, scryfall = load_data()

    df = merge_data(
        products,
        prices,
        scryfall
    )

    selected, flags = apply_filters(df)

    export_data(selected)

    show_results(df, selected, flags)

    print("\n" + "=" * 60)
    print("Selection completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
