
import re

from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pymongo import ASCENDING, DESCENDING

from backend.database import client, db
from backend.etl.analytics import history_analytics, opportunities, overview


# ============================================================
# APPLICATION
# ============================================================

app = FastAPI(
    title="MTG Intelligence API",
    description="Magic: The Gathering Market Intelligence",
    version="1.0.0"
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"]
)


# ============================================================
# ROOT
# ============================================================

@app.get("/")
def root():

    return {
        "application": "MTG Intelligence",
        "version": "1.0.0",
        "documentation": "/docs",
        "status": "online"
    }


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/api/health")
def health():

    try:

        client.admin.command("ping")

        return {
            "status": "healthy",
            "database": db.name,
            "mongodb": "connected"
        }

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )


# ============================================================
# MARKET OVERVIEW
# ============================================================

@app.get("/api/market/overview")
def market_overview():

    latest = db.current_prices.find_one(
        {},
        {"_id": 0, "date": 1},
        sort=[("date", DESCENDING)]
    )

    return {
        "total_products": (
            db.products.count_documents({})
        ),

        "top_6000": (
            db.products.count_documents({
                "is_top_6000": True
            })
        ),

        "surge_foil": (
            db.products.count_documents({
                "is_surge_foil": True
            })
        ),

        "variants": (
            db.products.count_documents({
                "is_variant": True
            })
        ),

        "star_trek": (
            db.products.count_documents({
                "is_star_trek": True
            })
        ),

        "total_sets": len(
            db.products.distinct(
                "set_name",
                {"set_name": {"$type": "string"}}
            )
        ),

        "historical_records": (
            db.price_history.estimated_document_count()
        ),

        "last_update": (
            latest.get("date") if latest else None
        ),

        "retention_days": 90
    }


@app.get("/api/market/insights")
def market_insights():
    """Detailed overview: collection/rareness averages and expensive cards."""
    products = list(db.products.find({}, {"_id": 0}))
    prices = list(db.current_prices.find({}, {"_id": 0}))
    latest = db.current_prices.find_one({}, {"_id": 0, "date": 1}, sort=[("date", DESCENDING)])
    return overview(products, prices, latest.get("date") if latest else None)


@app.get("/api/market/opportunities")
def market_opportunities(
    budget: Optional[float] = Query(None, ge=0),
    set_name: Optional[str] = None,
    rarity: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
):
    """Rank low-price cards below both trend and their 30-day average."""
    filters = {}
    if set_name:
        filters["set_name"] = set_name
    if rarity:
        filters["rarity"] = rarity.lower()
    products = list(db.products.find(filters, {"_id": 0}))
    prices = list(db.current_prices.find({}, {"_id": 0}))
    price_by_id = {item["idProduct"]: item for item in prices}
    merged = [{**product, **price_by_id.get(product["idProduct"], {})} for product in products]
    return {"currency": "EUR", "budget": budget, "items": opportunities(merged, budget)[:limit]}


@app.get("/api/cards/{product_id}/analytics")
def card_analytics(product_id: int):
    """Technical indicators calculated from the available daily snapshots."""
    product = db.products.find_one({"idProduct": product_id}, {"_id": 0, "cardmarket_name": 1})
    if not product:
        raise HTTPException(status_code=404, detail="Card not found")
    records = list(db.price_history.find({"p": product_id}, {"_id": 0}))
    return {"idProduct": product_id, "name": product["cardmarket_name"], "currency": "EUR", **history_analytics(records, product_id)}


# ============================================================
# CARD EXPLORER
# ============================================================

@app.get("/api/cards")
def get_cards(

    search: Optional[str] = Query(
        None,
        max_length=100
    ),

    set_name: Optional[str] = None,

    edition: Optional[str] = None,

    year: Optional[int] = Query(None, ge=1993, le=2100),

    finish: Optional[str] = None,

    rarity: Optional[str] = None,

    surge: Optional[bool] = None,

    variant: Optional[bool] = None,

    star_trek: Optional[bool] = None,

    popular: Optional[bool] = None,

    min_price: Optional[float] = Query(
        None,
        ge=0
    ),

    max_price: Optional[float] = Query(
        None,
        ge=0
    ),

    sort_by: str = "name",

    order: str = "asc",

    page: int = Query(
        1,
        ge=1
    ),

    limit: int = Query(
        24,
        ge=1,
        le=100
    )
):

    filters = {}

    if search:

        filters["cardmarket_name"] = {
            "$regex": re.escape(search),
            "$options": "i"
        }

    if set_name:
        filters["set_name"] = set_name

    if edition:
        filters["set"] = edition.lower()

    if finish:
        filters["finishes"] = finish.lower()

    if year:
        filters["released_at"] = {
            "$gte": f"{year:04d}-01-01",
            "$lt": f"{year + 1:04d}-01-01",
        }

    if rarity:
        filters["rarity"] = rarity.lower()

    if surge is not None:
        filters["is_surge_foil"] = surge

    if variant is not None:
        filters["is_variant"] = variant

    if star_trek is not None:
        filters["is_star_trek"] = star_trek

    if popular is not None:
        filters["is_top_6000"] = popular

    allowed_sorts = {
        "name": "cardmarket_name",
        "price": "prices.trend",
        "foil_price": "prices.trend-foil",
        "popularity": "edhrec_rank",
        "release_date": "released_at"
    }

    sort_field = allowed_sorts.get(sort_by)

    if sort_field is None:

        raise HTTPException(
            status_code=400,
            detail="Invalid sort field"
        )

    if order not in ["asc", "desc"]:

        raise HTTPException(
            status_code=400,
            detail="Invalid sort order"
        )

    if (
        min_price is not None
        and max_price is not None
        and min_price > max_price
    ):

        raise HTTPException(
            status_code=400,
            detail="Invalid price range"
        )

    sort_direction = (
        ASCENDING
        if order == "asc"
        else DESCENDING
    )

    pipeline = [

        {"$match": filters},

        {
            "$lookup": {
                "from": "current_prices",
                "localField": "idProduct",
                "foreignField": "idProduct",
                "as": "prices"
            }
        },

        {
            "$unwind": {
                "path": "$prices",
                "preserveNullAndEmptyArrays": True
            }
        }
    ]

    price_filter = {}

    if min_price is not None:
        price_filter["$gte"] = min_price

    if max_price is not None:
        price_filter["$lte"] = max_price

    if price_filter:

        pipeline.append({
            "$match": {
                "prices.trend": price_filter
            }
        })

    # Price sorts should never surface unavailable prices first.
    if sort_by in {"price", "foil_price"}:
        pipeline.append({
            "$match": {
                f"prices.{sort_field.split('.', 1)[1]}": {
                    "$type": "number"
                }
            }
        })

    # Star Trek cards should follow their collector number instead of the
    # alphabetical Cardmarket product name.  ``collector_number`` is stored
    # as text because some cards use values such as ``12a`` or ``12b``; the
    # numeric prefix keeps 2 before 10 while the raw value resolves ties.
    if star_trek:
        pipeline.append({
            "$addFields": {
                "collector_number_match": {
                    "$regexFind": {
                        "input": {"$ifNull": ["$collector_number", ""]},
                        "regex": "^[0-9]+"
                    }
                }
            }
        })
        pipeline.append({
            "$addFields": {
                "collector_number_numeric": {
                    "$convert": {
                        "input": "$collector_number_match.match",
                        "to": "int",
                        "onError": 999999,
                        "onNull": 999999
                    }
                }
            }
        })
        sort_field = "collector_number_numeric"

    pipeline.append({

        "$facet": {

            "metadata": [
                {"$count": "total"}
            ],

            "items": [

                {
                    "$sort": {
                        sort_field: sort_direction,
                        **({"collector_number": sort_direction} if star_trek else {}),
                        "idProduct": 1
                    }
                },

                {
                    "$skip": (page - 1) * limit
                },

                {
                    "$limit": limit
                },

                {
                    "$project": {
                        "_id": 0,
                        "collector_number_match": 0,
                        "collector_number_numeric": 0,
                        "prices._id": 0
                    }
                }
            ]
        }
    })

    result = list(
        db.products.aggregate(pipeline)
    )[0]

    total = (
        result["metadata"][0]["total"]
        if result["metadata"]
        else 0
    )

    return {
        "page": page,
        "limit": limit,
        "total": total,
        "total_pages": (
            (total + limit - 1) // limit
        ),
        "items": result["items"]
    }


# ============================================================
# CARD DETAILS
# ============================================================

@app.get("/api/cards/{product_id}")
def card_details(product_id: int):

    product = db.products.find_one(
        {"idProduct": product_id},
        {"_id": 0}
    )

    if product is None:

        raise HTTPException(
            status_code=404,
            detail="Card not found"
        )

    prices = db.current_prices.find_one(
        {"idProduct": product_id},
        {"_id": 0}
    )

    product["prices"] = prices

    return product


# ============================================================
# PRICE HISTORY
# ============================================================

@app.get("/api/cards/{product_id}/history")
def card_history(

    product_id: int,

    days: int = Query(
        90,
        ge=1,
        le=90
    )
):

    product = db.products.find_one(
        {"idProduct": product_id},
        {"_id": 0, "cardmarket_name": 1}
    )

    if not product:

        raise HTTPException(
            status_code=404,
            detail="Card not found"
        )

    latest = db.price_history.find_one(
        {"p": product_id},
        {"_id": 0, "d": 1},
        sort=[("d", DESCENDING)]
    )

    if not latest:

        return {
            "idProduct": product_id,
            "name": product["cardmarket_name"],
            "currency": "EUR",
            "history": []
        }

    cutoff = latest["d"] - timedelta(
        days=days - 1
    )

    records = db.price_history.find(
        {
            "p": product_id,
            "d": {"$gte": cutoff}
        },
        {"_id": 0}
    ).sort("d", ASCENDING)

    def euros(value):

        if value is None:
            return None

        return value / 100

    history = []

    for record in records:

        history.append({

            "date": record["d"].strftime(
                "%Y-%m-%d"
            ),

            "trend": euros(
                record.get("t")
            ),

            "low": euros(
                record.get("l")
            ),

            "trend_foil": euros(
                record.get("tf")
            ),

            "low_foil": euros(
                record.get("lf")
            )
        })

    return {
        "idProduct": product_id,
        "name": product["cardmarket_name"],
        "currency": "EUR",
        "history": history
    }


# ============================================================
# MARKET MOVERS
# ============================================================

@app.get("/api/market/movers")
def market_movers(

    period: int = Query(
        7,
        ge=1,
        le=90
    ),

    direction: str = "gainers",

    foil: bool = False,

    min_price: float = Query(
        1.0,
        gt=0
    ),

    limit: int = Query(
        20,
        ge=1,
        le=100
    )
):

    if period not in [1, 7, 30, 90]:

        raise HTTPException(
            status_code=400,
            detail="Period must be 1, 7, 30 or 90"
        )

    if direction not in ["gainers", "losers"]:

        raise HTTPException(
            status_code=400,
            detail="Invalid direction"
        )

    if period == 90:
        latest = db.current_prices.find_one(
            {"trend": {"$type": "number"}},
            {"_id": 0, "date": 1},
            sort=[("date", DESCENDING)]
        )

        if not latest:
            return {
                "period": period,
                "direction": direction,
                "foil": foil,
                "currency": "EUR",
                "method": "historical_snapshot",
                "items": []
            }

        cutoff = latest["date"] - timedelta(days=90)
        price_field = "trend-foil" if foil else "trend"
        history_field = "tf" if foil else "t"
        sort_direction = -1 if direction == "gainers" else 1
        change_filter = {"$gt": 0} if direction == "gainers" else {"$lt": 0}

        pipeline = [
            {"$match": {price_field: {"$gte": min_price}}},
            {"$lookup": {
                "from": "price_history",
                "let": {"product_id": "$idProduct"},
                "pipeline": [
                    {"$match": {"$expr": {"$and": [
                        {"$eq": ["$p", "$$product_id"]},
                        {"$lte": ["$d", cutoff]},
                        {"$ne": [f"${history_field}", None]}
                    ]}}},
                    {"$sort": {"d": -1}},
                    {"$limit": 1}
                ],
                "as": "history"
            }},
            {"$unwind": "$history"},
            {"$addFields": {
                "reference_price": f"$history.{history_field}",
                "current_price": f"${price_field}",
                "change_pct": {"$multiply": [
                    {"$divide": [
                        {"$subtract": [f"${price_field}", f"$history.{history_field}"]},
                        f"$history.{history_field}"
                    ]},
                    100
                ]}
            }},
            {"$match": {"change_pct": change_filter}},
            {"$sort": {"change_pct": sort_direction, "idProduct": 1}},
            {"$limit": limit},
            {"$lookup": {
                "from": "products",
                "localField": "idProduct",
                "foreignField": "idProduct",
                "as": "product"
            }},
            {"$unwind": "$product"},
            {"$project": {
                "_id": 0,
                "idProduct": 1,
                "name": "$product.cardmarket_name",
                "set_name": "$product.set_name",
                "image_uri": "$product.image_uri",
                "current_price": 1,
                "reference_price": 1,
                "change_pct": {"$round": ["$change_pct", 2]}
            }}
        ]

        return {
            "period": period,
            "direction": direction,
            "foil": foil,
            "currency": "EUR",
            "method": "historical_snapshot",
            "items": list(db.current_prices.aggregate(pipeline))
        }

    # Until sufficient daily history is available,
    # use Cardmarket rolling price averages.

    trend_field = (
        "trend-foil"
        if foil
        else "trend"
    )

    average_field = (
        f"avg{period}-foil"
        if foil
        else f"avg{period}"
    )

    sort_direction = (
        -1 if direction == "gainers" else 1
    )

    change_filter = (
        {"$gt": 0}
        if direction == "gainers"
        else {"$lt": 0}
    )

    pipeline = [

        {
            "$match": {

                trend_field: {
                    "$gte": min_price
                },

                average_field: {
                    "$gt": 0
                }
            }
        },

        {
            "$addFields": {

                "reference_price": (
                    f"${average_field}"
                ),

                "current_price": (
                    f"${trend_field}"
                ),

                "change_pct": {

                    "$multiply": [

                        {
                            "$divide": [

                                {
                                    "$subtract": [
                                        f"${trend_field}",
                                        f"${average_field}"
                                    ]
                                },

                                f"${average_field}"
                            ]
                        },

                        100
                    ]
                }
            }
        },

        {
            "$match": {
                "change_pct": change_filter
            }
        },

        {
            "$sort": {
                "change_pct": sort_direction,
                "idProduct": 1
            }
        },

        {
            "$limit": limit
        },

        {
            "$lookup": {
                "from": "products",
                "localField": "idProduct",
                "foreignField": "idProduct",
                "as": "product"
            }
        },

        {
            "$unwind": "$product"
        },

        {
            "$project": {

                "_id": 0,

                "idProduct": 1,

                "name": "$product.cardmarket_name",

                "set_name": "$product.set_name",

                "image_uri": "$product.image_uri",

                "current_price": 1,

                "reference_price": 1,

                "change_pct": {
                    "$round": ["$change_pct", 2]
                }
            }
        }
    ]

    items = list(
        db.current_prices.aggregate(pipeline)
    )

    return {
        "period": period,
        "direction": direction,
        "foil": foil,
        "currency": "EUR",
        "method": "trend_vs_rolling_average",
        "items": items
    }


# ============================================================
# COLLECTIONS / SETS
# ============================================================

@app.get("/api/sets")
def get_sets():

    pipeline = [

        {
            "$match": {
                "set_name": {
                    "$type": "string"
                }
            }
        },

        {
            "$group": {

                "_id": "$set_name",

                "total_cards": {
                    "$sum": 1
                },

                "set_code": {
                    "$first": "$set"
                }
            }
        },

        {
            "$project": {
                "_id": 0,
                "name": "$_id",
                "set_code": 1,
                "total_cards": 1
            }
        },

        {
            "$sort": {
                "name": 1
            }
        }
    ]

    return list(
        db.products.aggregate(pipeline)
    )
