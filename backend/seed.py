import json
import sqlite3
from pathlib import Path
from .db import get_db


def seed():
    base = Path(__file__).resolve().parent.parent / "data"
    conn = get_db()
    with (base / "restaurants.json").open(encoding="utf-8") as f:
        restaurants = json.load(f)
    with (base / "dishes.json").open(encoding="utf-8") as f:
        dishes = json.load(f)
    conn.executemany(
        "INSERT OR REPLACE INTO restaurants VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(r["id"], r["name"], r["city"], r["cuisine"], r["description"], r["lat"],
          r["lng"], r["rating"], r["open_hours"], int(r["is_open"]), r["price_band"])
         for r in restaurants],
    )
    conn.executemany(
        "INSERT OR REPLACE INTO dishes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(d["id"], d["restaurant_id"], d["name"], d["veg_type"], int(d["jain_friendly"]),
          d["spice_level"], json.dumps(d["allergens"]), d["price"], d["prep_minutes"], d["rating"])
         for d in dishes],
    )
    conn.commit()
    conn.close()
    return len(restaurants), len(dishes)
