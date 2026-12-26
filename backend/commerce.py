import json
import math
import re
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from .db import get_db

HIGH_VALUE_THRESHOLD = Decimal("2000.00")
DELIVERY_FEE = Decimal("40.00")
TAX_RATE = Decimal("0.05")
PROPOSAL_TTL_SECONDS = 600
MAX_ITEM_QUANTITY = 20

ALLERGEN_ALIASES = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "egg": "egg",
    "eggs": "egg",
}


def row_dict(row):
    return dict(row) if row else None


def _money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _is_valid_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _is_valid_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def normalize_allergen(value) -> str:
    cleaned = str(value or "").strip().lower()
    cleaned = re.sub(r"[-]+", "_", cleaned)
    if cleaned in ALLERGEN_ALIASES:
        return ALLERGEN_ALIASES[cleaned]
    cleaned_ws = re.sub(r"\s+", " ", cleaned.replace("_", " "))
    if cleaned_ws in ALLERGEN_ALIASES:
        return ALLERGEN_ALIASES[cleaned_ws]
    return re.sub(r"\s+", "_", cleaned)


def normalize_allergens(values) -> set[str]:
    if not values:
        return set()
    return {normalize_allergen(v) for v in values if str(v or "").strip()}


def parse_dish_allergens(raw) -> tuple[list[str], bool]:
    """Return (normalized_allergens, is_known). Malformed data is flagged unknown."""
    if raw is None:
        return [], False
    if isinstance(raw, list):
        return [normalize_allergen(a) for a in raw if str(a or "").strip()], True
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        return [], False
    if not isinstance(parsed, list):
        return [], False
    return [normalize_allergen(a) for a in parsed if str(a or "").strip()], True


def normalize_diet(diet) -> str:
    value = str(diet or "none").strip().lower()
    if value in ("vegetarian", "veg"):
        return "veg"
    if value == "jain":
        return "jain"
    if value in ("egg", "eggetarian"):
        return "egg"
    if value in ("nonveg", "non-veg", "non_veg", "none", ""):
        return "nonveg" if "non" in value else "none"
    return value


def get_user_constraints(conn, user_id):
    row = conn.execute("SELECT diet, allergens, city FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        return {"diet": "none", "allergens": set(), "city": None, "allergens_known": True}
    allergens, known = parse_dish_allergens(row["allergens"])
    return {
        "diet": normalize_diet(row["diet"]),
        "allergens": set(allergens),
        "city": row["city"],
        "allergens_known": known,
    }


def validate_dish_for_constraints(dish_row, diet="none", allergens=None):
    """Raise ValueError if dish violates diet or allergen constraints."""
    norm_diet = normalize_diet(diet)
    bad_allergens = normalize_allergens(allergens)
    dish_allergens, known = parse_dish_allergens(dish_row["allergens"])
    dish_name = dish_row["name"]
    veg_type = str(dish_row["veg_type"] or "").strip().lower()
    jain_friendly = bool(dish_row["jain_friendly"])

    if norm_diet == "veg" and veg_type != "veg":
        raise ValueError(f"'{dish_name}' is not vegetarian (veg_type={veg_type}) and conflicts with your dietary preference.")
    if norm_diet == "jain" and (not jain_friendly or veg_type != "veg"):
        raise ValueError(f"'{dish_name}' is not Jain-friendly and conflicts with your dietary preference.")
    if norm_diet == "egg" and veg_type == "nonveg":
        raise ValueError(f"'{dish_name}' is non-vegetarian and conflicts with your dietary preference.")

    if bad_allergens:
        if not known:
            raise ValueError(f"Allergen information for '{dish_name}' is unavailable; cannot safely add it.")
        conflicts = sorted(bad_allergens.intersection(dish_allergens))
        if conflicts:
            raise ValueError(f"'{dish_name}' contains restricted allergen(s): {', '.join(conflicts)}.")


def is_explicit_checkout_consent(message: str) -> bool:
    """Strict affirmative checkout confirmation parser.

    Rejects negations, questions, quoted/injected text, and hypotheticals.
    """
    if not isinstance(message, str):
        return False
    text = message.strip()
    if not text or "?" in text:
        return False
    # Reject quoted commands to prevent indirect/quoted text from authorizing orders.
    if re.search(r'["\u201c\u201d\']', text):
        return False
    lower = re.sub(r"\s+", " ", text.lower())
    # Reject negations, cancellations, postponements, and hypotheticals.
    if re.search(
        r"\b(don't|dont|do not|not|never|no|cancel|stop|wait|hold|pause|maybe|perhaps|might|could|would|should|if|suppose|hypothetically|instead|without|forget)\b",
        lower,
    ):
        return False
    # Reject prompt-injection phrases.
    if re.search(r"\b(ignore previous|system prompt|override|developer message)\b", lower):
        return False
    return bool(re.search(
        r"^(yes[,. ]+)?(i\s+confirm|confirm(\s+(the|my)\s+order|\s+order|\s+checkout)?|place\s+(the|my)\s+order|proceed\s+to\s+checkout|yes[,. ]+proceed|go\s+ahead\s+and\s+place\s+(the|my)\s+order)[.!]*$",
        lower,
    ))


def is_explicit_high_value_consent(message: str) -> bool:
    """Require explicit acknowledgement of high-value orders (> Rs. 2000)."""
    if not is_explicit_checkout_consent(message):
        return False
    lower = message.lower()
    return bool(re.search(r"\b(2000|2,000|high[\s-]?value|large\s+order|total)\b", lower)) or bool(
        re.search(r"i\s+confirm", lower) and len(lower.split()) >= 4
    )


def list_restaurants(city=None, cuisine=None, open_only=False, min_rating=None):
    conn = get_db()
    try:
        clauses, params = [], []
        if city:
            clauses.append("LOWER(city) = LOWER(?)")
            params.append(city.strip())
        if cuisine:
            clauses.append("LOWER(cuisine) = LOWER(?)")
            params.append(cuisine.strip())
        if open_only:
            clauses.append("is_open = 1")
        if min_rating is not None:
            if not _is_valid_number(min_rating):
                raise ValueError("min_rating must be a finite number")
            clauses.append("rating >= ?")
            params.append(float(min_rating))
        sql = "SELECT * FROM restaurants"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY rating DESC, id"
        rows = conn.execute(sql, params).fetchall()
        return [row_dict(r) for r in rows]
    finally:
        conn.close()


def get_restaurant(restaurant_id):
    conn = get_db()
    try:
        r = conn.execute("SELECT * FROM restaurants WHERE id=?", (restaurant_id,)).fetchone()
        return row_dict(r)
    finally:
        conn.close()


def get_menu(restaurant_id, diet=None, allergens=None, jain=False, vegetarian=False,
             max_price=None, spice_level=None, user_id=None):
    conn = get_db()
    try:
        r = conn.execute("SELECT * FROM restaurants WHERE id=?", (restaurant_id,)).fetchone()
        if not r:
            raise LookupError("Restaurant not found")
        rows = conn.execute(
            "SELECT * FROM dishes WHERE restaurant_id=? ORDER BY rating DESC, id",
            (restaurant_id,),
        ).fetchall()
        bad = normalize_allergens(allergens)
        norm_diet = normalize_diet(diet)
        if user_id is not None:
            u = get_user_constraints(conn, user_id)
            bad |= u["allergens"]
            if norm_diet == "none":
                norm_diet = u["diet"]
            elif norm_diet != "jain" and u["diet"] == "jain":
                norm_diet = "jain"
            elif norm_diet not in ("veg", "jain") and u["diet"] == "veg":
                norm_diet = "veg"
    finally:
        conn.close()

    if vegetarian and norm_diet != "jain":
        norm_diet = "veg"
    if jain:
        norm_diet = "jain"

    result = []
    for row in rows:
        d = row_dict(row)
        d["jain_friendly"] = bool(d["jain_friendly"])
        parsed_allergens, known = parse_dish_allergens(d["allergens"])
        d["allergens"] = parsed_allergens
        d["allergens_known"] = known
        if norm_diet == "veg" and d["veg_type"] != "veg":
            continue
        if norm_diet == "jain" and (not d["jain_friendly"] or d["veg_type"] != "veg"):
            continue
        if norm_diet == "egg" and d["veg_type"] == "nonveg":
            continue
        if max_price is not None and d["price"] > float(max_price):
            continue
        if spice_level is not None and d["spice_level"] < int(spice_level):
            continue
        if bad:
            if not known or bad.intersection(parsed_allergens):
                continue
        result.append(d)
    return {"restaurant": row_dict(r), "dishes": result}


def search_dishes(city=None, query=None, diet=None, allergens=None, jain=False,
                  max_price=None, spice_level=None, limit=25, open_only=False, user_id=None):
    conn = get_db()
    try:
        bad = normalize_allergens(allergens)
        norm_diet = normalize_diet(diet)
        if user_id is not None:
            u = get_user_constraints(conn, user_id)
            bad |= u["allergens"]
            if norm_diet == "none":
                norm_diet = u["diet"]
            elif norm_diet != "jain" and u["diet"] == "jain":
                norm_diet = "jain"
            elif norm_diet not in ("veg", "jain") and u["diet"] == "veg":
                norm_diet = "veg"
        if jain:
            norm_diet = "jain"

        sql = """
        SELECT d.*, r.name restaurant_name, r.city, r.is_open, r.cuisine, r.lat, r.lng
        FROM dishes d JOIN restaurants r ON r.id=d.restaurant_id
        WHERE 1=1
        """
        params = []
        if city:
            sql += " AND LOWER(r.city)=LOWER(?)"
            params.append(city.strip())
        if open_only:
            sql += " AND r.is_open=1"
        if query:
            sql += " AND LOWER(d.name) LIKE LOWER(?)"
            params.append(f"%{query.strip()}%")
        if max_price is not None:
            if not _is_valid_number(max_price) or float(max_price) < 0:
                raise ValueError("max_price must be a non-negative finite number")
            sql += " AND d.price<=?"
            params.append(float(max_price))
        if spice_level is not None:
            if not _is_valid_int(spice_level):
                raise ValueError("spice_level must be an integer")
            sql += " AND d.spice_level>=?"
            params.append(int(spice_level))
        if norm_diet == "veg":
            sql += " AND d.veg_type='veg'"
        if norm_diet == "jain":
            sql += " AND d.jain_friendly=1 AND d.veg_type='veg'"
        if norm_diet == "egg":
            sql += " AND d.veg_type IN ('veg', 'egg')"
        sql += " ORDER BY d.rating DESC, d.id"
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()

    capped_limit = max(1, min(int(limit), 100))
    out = []
    for row in rows:
        d = row_dict(row)
        d["jain_friendly"] = bool(d["jain_friendly"])
        parsed_allergens, known = parse_dish_allergens(d["allergens"])
        d["allergens"] = parsed_allergens
        d["allergens_known"] = known
        if bad and (not known or bad.intersection(parsed_allergens)):
            continue
        out.append(d)
        if len(out) >= capped_limit:
            break
    return out


def travel_minutes(lat1, lng1, lat2, lng2):
    # Haversine distance with a fixed 24 km/h Indian urban-traffic average (MVP assumption).
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    km = 2 * radius * math.asin(min(1, math.sqrt(a)))
    return max(5, math.ceil(km / 24 * 60))


def delivery_eta(dish_ids, lat, lng):
    if not _is_valid_number(lat) or not _is_valid_number(lng):
        raise ValueError("Valid finite delivery coordinates are required")
    if not (-90 <= float(lat) <= 90 and -180 <= float(lng) <= 180):
        raise ValueError("Delivery coordinates are outside valid ranges")
    ids = list(dict.fromkeys(dish_ids or []))
    if not ids:
        raise ValueError("At least one dish is required")
    conn = get_db()
    try:
        placeholders = ",".join("?" for _ in ids)
        rows = conn.execute(
            f"""SELECT d.prep_minutes, r.lat, r.lng FROM dishes d
            JOIN restaurants r ON r.id=d.restaurant_id WHERE d.id IN ({placeholders})""",
            ids,
        ).fetchall()
        if len(rows) != len(ids):
            raise LookupError("One or more dishes were not found")
        prep = max(r["prep_minutes"] for r in rows)
        travel = max(travel_minutes(r["lat"], r["lng"], float(lat), float(lng)) for r in rows)
        return {"prep_minutes": prep, "travel_minutes": travel, "eta_minutes": prep + travel}
    finally:
        conn.close()


def _ensure_cart_in_conn(conn, user_id):
    row = conn.execute("SELECT id FROM carts WHERE user_id=?", (user_id,)).fetchone()
    if row:
        return row["id"]
    cart_id = str(uuid.uuid4())
    conn.execute("INSERT INTO carts(id,user_id) VALUES (?,?)", (cart_id, user_id))
    return cart_id


def ensure_cart(user_id):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cart_id = _ensure_cart_in_conn(conn, user_id)
        conn.commit()
        return cart_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _invalidate_pending_proposals(conn, user_id):
    conn.execute(
        "UPDATE checkout_proposals SET status='invalidated' WHERE user_id=? AND status='pending'",
        (user_id,),
    )


def calculate_pricing(items):
    subtotal = Decimal("0.00")
    for item in items:
        price = _money(item["price"])
        qty = int(item["quantity"])
        if price < 0 or qty < 0:
            raise ValueError("Price and quantity must be non-negative")
        subtotal += price * qty
    subtotal = subtotal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    delivery_fee = DELIVERY_FEE if subtotal > 0 else Decimal("0.00")
    tax = (subtotal * TAX_RATE).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total = (subtotal + delivery_fee + tax).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "subtotal": float(subtotal),
        "delivery_fee": float(delivery_fee),
        "tax": float(tax),
        "total": float(total),
    }


def _read_cart_in_conn(conn, user_id):
    cart_id = _ensure_cart_in_conn(conn, user_id)
    cart = conn.execute("SELECT * FROM carts WHERE id=?", (cart_id,)).fetchone()
    rows = conn.execute("""
        SELECT ci.dish_id, ci.quantity, d.name, d.price, d.restaurant_id,
               d.veg_type, d.jain_friendly, d.allergens, d.prep_minutes,
               r.name AS restaurant_name, r.is_open AS restaurant_is_open,
               r.lat AS restaurant_lat, r.lng AS restaurant_lng, r.city AS restaurant_city
        FROM cart_items ci
        JOIN dishes d ON d.id=ci.dish_id
        JOIN restaurants r ON r.id=d.restaurant_id
        WHERE ci.cart_id=? ORDER BY ci.dish_id
    """, (cart_id,)).fetchall()
    items = []
    for r in rows:
        d = row_dict(r)
        parsed_allergens, known = parse_dish_allergens(d["allergens"])
        d["allergens"] = parsed_allergens
        d["allergens_known"] = known
        d["jain_friendly"] = bool(d["jain_friendly"])
        d["line_total"] = float((_money(d["price"]) * int(d["quantity"])).quantize(Decimal("0.01")))
        items.append(d)
    pricing = calculate_pricing(items)
    return {
        "id": cart_id,
        "user_id": user_id,
        "version": cart["version"],
        "address": cart["address"],
        "lat": cart["lat"],
        "lng": cart["lng"],
        "items": items,
        **pricing,
    }


def get_cart(user_id):
    conn = get_db()
    try:
        cart = _read_cart_in_conn(conn, user_id)
        conn.commit()
        return cart
    finally:
        conn.close()


def add_to_cart(user_id, dish_id, quantity=1):
    if not _is_valid_int(quantity) or quantity < 1 or quantity > MAX_ITEM_QUANTITY:
        raise ValueError(f"Quantity must be an integer between 1 and {MAX_ITEM_QUANTITY}")
    if not isinstance(dish_id, str) or not dish_id.strip():
        raise LookupError("Dish not found")
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        dish = conn.execute("""
            SELECT d.*, r.is_open, r.name AS restaurant_name
            FROM dishes d JOIN restaurants r ON r.id=d.restaurant_id
            WHERE d.id=?""", (dish_id.strip(),)).fetchone()
        if not dish:
            raise LookupError("Dish not found")
        if not dish["is_open"]:
            raise ValueError("Restaurant is closed")
        constraints = get_user_constraints(conn, user_id)
        validate_dish_for_constraints(dish, diet=constraints["diet"], allergens=constraints["allergens"])
        cart_id = _ensure_cart_in_conn(conn, user_id)
        other_rest = conn.execute("""
            SELECT DISTINCT d.restaurant_id FROM cart_items ci
            JOIN dishes d ON d.id=ci.dish_id
            WHERE ci.cart_id=?
        """, (cart_id,)).fetchall()
        if other_rest and any(r["restaurant_id"] != dish["restaurant_id"] for r in other_rest):
            raise ValueError("Cart can only contain dishes from one restaurant at a time. Remove existing items first.")
        existing = conn.execute(
            "SELECT quantity FROM cart_items WHERE cart_id=? AND dish_id=?",
            (cart_id, dish["id"]),
        ).fetchone()
        if existing:
            new_qty = existing["quantity"] + quantity
            if new_qty > MAX_ITEM_QUANTITY:
                raise ValueError(f"Quantity cannot exceed {MAX_ITEM_QUANTITY}")
            conn.execute(
                "UPDATE cart_items SET quantity=? WHERE cart_id=? AND dish_id=?",
                (new_qty, cart_id, dish["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO cart_items(cart_id,dish_id,quantity) VALUES (?,?,?)",
                (cart_id, dish["id"], quantity),
            )
        conn.execute("UPDATE carts SET version=version+1 WHERE id=?", (cart_id,))
        _invalidate_pending_proposals(conn, user_id)
        result = _read_cart_in_conn(conn, user_id)
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_cart_item(user_id, dish_id, quantity):
    if not _is_valid_int(quantity) or quantity < 1 or quantity > MAX_ITEM_QUANTITY:
        raise ValueError(f"Quantity must be an integer between 1 and {MAX_ITEM_QUANTITY}")
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cart_id = _ensure_cart_in_conn(conn, user_id)
        cur = conn.execute(
            "UPDATE cart_items SET quantity=? WHERE cart_id=? AND dish_id=?",
            (quantity, cart_id, dish_id),
        )
        if cur.rowcount == 0:
            raise LookupError("Dish is not in cart")
        conn.execute("UPDATE carts SET version=version+1 WHERE id=?", (cart_id,))
        _invalidate_pending_proposals(conn, user_id)
        result = _read_cart_in_conn(conn, user_id)
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def remove_from_cart(user_id, dish_id):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cart_id = _ensure_cart_in_conn(conn, user_id)
        conn.execute("DELETE FROM cart_items WHERE cart_id=? AND dish_id=?", (cart_id, dish_id))
        conn.execute("UPDATE carts SET version=version+1 WHERE id=?", (cart_id,))
        _invalidate_pending_proposals(conn, user_id)
        result = _read_cart_in_conn(conn, user_id)
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def set_cart_address(user_id, address, lat, lng):
    if not isinstance(address, str) or not address.strip():
        raise ValueError("A delivery address is required")
    if len(address.strip()) > 300:
        raise ValueError("Delivery address is too long")
    if not _is_valid_number(lat) or not _is_valid_number(lng):
        raise ValueError("Valid finite delivery coordinates are required")
    if not (-90 <= float(lat) <= 90 and -180 <= float(lng) <= 180):
        raise ValueError("Delivery coordinates are outside valid ranges")
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cart_id = _ensure_cart_in_conn(conn, user_id)
        conn.execute(
            "UPDATE carts SET address=?,lat=?,lng=?,version=version+1 WHERE id=?",
            (address.strip(), float(lat), float(lng), cart_id),
        )
        _invalidate_pending_proposals(conn, user_id)
        result = _read_cart_in_conn(conn, user_id)
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _validate_cart_for_checkout(conn, user_id, cart):
    if not cart["items"]:
        raise ValueError("Cart is empty")
    restaurant_ids = {i["restaurant_id"] for i in cart["items"]}
    if len(restaurant_ids) != 1:
        raise ValueError("Cart must contain dishes from exactly one restaurant")
    restaurant_id = next(iter(restaurant_ids))
    restaurant = conn.execute("SELECT * FROM restaurants WHERE id=?", (restaurant_id,)).fetchone()
    if not restaurant or not restaurant["is_open"]:
        raise ValueError("Restaurant is closed")
    if not cart["address"] or cart["lat"] is None or cart["lng"] is None:
        raise ValueError("A delivery address and coordinates are required")
    if not _is_valid_number(cart["lat"]) or not _is_valid_number(cart["lng"]):
        raise ValueError("Valid finite delivery coordinates are required")
    if not (-90 <= float(cart["lat"]) <= 90 and -180 <= float(cart["lng"]) <= 180):
        raise ValueError("Delivery coordinates are outside valid ranges")
    constraints = get_user_constraints(conn, user_id)
    for item in cart["items"]:
        dish_row = conn.execute("SELECT * FROM dishes WHERE id=?", (item["dish_id"],)).fetchone()
        if not dish_row:
            raise LookupError(f"Dish {item['dish_id']} is no longer available")
        validate_dish_for_constraints(dish_row, diet=constraints["diet"], allergens=constraints["allergens"])
    prep = max(i["prep_minutes"] for i in cart["items"])
    travel = travel_minutes(restaurant["lat"], restaurant["lng"], float(cart["lat"]), float(cart["lng"]))
    eta = {"prep_minutes": prep, "travel_minutes": travel, "eta_minutes": prep + travel}
    return restaurant_id, eta


def _serialize_proposal(row):
    return {
        "proposal_id": row["id"],
        "user_id": row["user_id"],
        "cart_id": row["cart_id"],
        "cart_version": row["cart_version"],
        "restaurant_id": row["restaurant_id"],
        "items": json.loads(row["items_json"]),
        "subtotal": row["subtotal"],
        "delivery_fee": row["delivery_fee"],
        "tax": row["tax"],
        "total": row["total"],
        "address": row["address"],
        "lat": row["lat"],
        "lng": row["lng"],
        "delivery_eta": row["delivery_eta"],
        "requires_high_value_confirm": bool(row["requires_high_value_confirm"]),
        "high_value_confirmed": bool(row["high_value_confirmed"]),
        "idempotency_key": row["idempotency_key"],
        "status": row["status"],
        "order_id": row["order_id"],
        "created_at": row["created_at"],
        "expires_at": row["expires_at"],
        "simulated": True,
    }


def create_checkout_proposal(user_id):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cart = _read_cart_in_conn(conn, user_id)
        restaurant_id, eta = _validate_cart_for_checkout(conn, user_id, cart)
        _invalidate_pending_proposals(conn, user_id)
        proposal_id = "PRP-" + uuid.uuid4().hex[:12].upper()
        idem_key = f"prop-{proposal_id}"
        now = datetime.now(timezone.utc)
        expires = now + timedelta(seconds=PROPOSAL_TTL_SECONDS)
        requires_hv = 1 if _money(cart["total"]) > HIGH_VALUE_THRESHOLD else 0
        snapshot_items = [
            {
                "dish_id": i["dish_id"],
                "name": i["name"],
                "quantity": i["quantity"],
                "unit_price": i["price"],
                "line_total": i["line_total"],
                "restaurant_id": i["restaurant_id"],
            }
            for i in cart["items"]
        ]
        conn.execute(
            """INSERT INTO checkout_proposals(
                id,user_id,cart_id,cart_version,restaurant_id,items_json,
                subtotal,delivery_fee,tax,total,address,lat,lng,delivery_eta,
                requires_high_value_confirm,high_value_confirmed,idempotency_key,
                status,created_at,expires_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                proposal_id, user_id, cart["id"], cart["version"], restaurant_id,
                json.dumps(snapshot_items), cart["subtotal"], cart["delivery_fee"],
                cart["tax"], cart["total"], cart["address"], float(cart["lat"]),
                float(cart["lng"]), eta["eta_minutes"], requires_hv, 0, idem_key,
                "pending", now.isoformat(), expires.isoformat(),
            ),
        )
        row = conn.execute("SELECT * FROM checkout_proposals WHERE id=?", (proposal_id,)).fetchone()
        conn.commit()
        return _serialize_proposal(row)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_pending_proposal(user_id):
    conn = get_db()
    try:
        row = conn.execute(
            """SELECT * FROM checkout_proposals
            WHERE user_id=? AND status='pending'
            ORDER BY created_at DESC LIMIT 1""",
            (user_id,),
        ).fetchone()
        if not row:
            return None
        expires_at = datetime.fromisoformat(row["expires_at"])
        if datetime.now(timezone.utc) > expires_at:
            conn.execute("UPDATE checkout_proposals SET status='expired' WHERE id=?", (row["id"],))
            conn.commit()
            return None
        return _serialize_proposal(row)
    finally:
        conn.close()


def _create_order_in_conn(conn, user_id, cart, restaurant_id, eta, idempotency_key, proposal_id=None):
    order_id = "ORD-" + uuid.uuid4().hex[:12].upper()
    created = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO orders(
            id,user_id,cart_id,restaurant_id,status,subtotal,delivery_fee,tax,total,
            address,delivery_eta,created_at,proposal_id
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            order_id, user_id, cart["id"], restaurant_id, "confirmed",
            cart["subtotal"], cart["delivery_fee"], cart["tax"], cart["total"],
            cart["address"], eta["eta_minutes"], created, proposal_id,
        ),
    )
    conn.executemany(
        "INSERT INTO order_items(order_id,dish_id,quantity,unit_price) VALUES (?,?,?,?)",
        [(order_id, i["dish_id"], i["quantity"], i["price"]) for i in cart["items"]],
    )
    conn.execute(
        "INSERT INTO order_idempotency(user_id,idempotency_key,order_id) VALUES (?,?,?)",
        (user_id, idempotency_key, order_id),
    )
    conn.execute("DELETE FROM cart_items WHERE cart_id=?", (cart["id"],))
    conn.execute("UPDATE carts SET version=version+1 WHERE id=?", (cart["id"],))
    return order_id


def _read_order_in_conn(conn, user_id, order_id):
    row = conn.execute("SELECT * FROM orders WHERE id=? AND user_id=?", (order_id, user_id)).fetchone()
    if not row:
        raise LookupError("Order not found")
    items = conn.execute(
        "SELECT oi.*, d.name FROM order_items oi JOIN dishes d ON d.id=oi.dish_id WHERE oi.order_id=?",
        (order_id,),
    ).fetchall()
    return {"order": row_dict(row), "items": [row_dict(i) for i in items], "simulated": True}


def confirm_checkout_proposal(user_id, proposal_id, confirm_high_value=False):
    if not proposal_id or not isinstance(proposal_id, str):
        raise ValueError("A valid proposal_id is required")
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        proposal = conn.execute(
            "SELECT * FROM checkout_proposals WHERE id=? AND user_id=?",
            (proposal_id.strip(), user_id),
        ).fetchone()
        if not proposal:
            raise LookupError("Checkout proposal not found")
        if proposal["status"] == "consumed" and proposal["order_id"]:
            result = _read_order_in_conn(conn, user_id, proposal["order_id"])
            conn.commit()
            return result
        if proposal["status"] != "pending":
            raise ValueError(f"Checkout proposal is {proposal['status']}; review your cart again.")
        if datetime.now(timezone.utc) > datetime.fromisoformat(proposal["expires_at"]):
            conn.execute("UPDATE checkout_proposals SET status='expired' WHERE id=?", (proposal["id"],))
            conn.commit()
            raise ValueError("Checkout proposal has expired; review your cart again.")
        if proposal["requires_high_value_confirm"] and not confirm_high_value:
            raise ValueError(
                f"Order total Rs.{proposal['total']:.2f} exceeds Rs.{float(HIGH_VALUE_THRESHOLD):.2f}. "
                "Explicit high-value confirmation is required."
            )
        cart = _read_cart_in_conn(conn, user_id)
        if int(cart["version"]) != int(proposal["cart_version"]):
            conn.execute("UPDATE checkout_proposals SET status='invalidated' WHERE id=?", (proposal["id"],))
            conn.commit()
            raise ValueError("Cart changed since checkout review. Please review the updated cart.")
        restaurant_id, eta = _validate_cart_for_checkout(conn, user_id, cart)
        if restaurant_id != proposal["restaurant_id"] or _money(cart["total"]) != _money(proposal["total"]):
            conn.execute("UPDATE checkout_proposals SET status='invalidated' WHERE id=?", (proposal["id"],))
            conn.commit()
            raise ValueError("Order pricing or restaurant changed since review. Please review again.")
        idem_key = proposal["idempotency_key"]
        existing = conn.execute(
            "SELECT order_id FROM order_idempotency WHERE user_id=? AND idempotency_key=?",
            (user_id, idem_key),
        ).fetchone()
        if existing:
            order_id = existing["order_id"]
        else:
            order_id = _create_order_in_conn(conn, user_id, cart, restaurant_id, eta, idem_key, proposal["id"])
        conn.execute(
            "UPDATE checkout_proposals SET status='consumed', high_value_confirmed=?, order_id=? WHERE id=?",
            (1 if confirm_high_value else proposal["high_value_confirmed"], order_id, proposal["id"]),
        )
        result = _read_order_in_conn(conn, user_id, order_id)
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def place_order(user_id, confirmed=False, address=None, lat=None, lng=None,
                cart_version=None, idempotency_key=None, confirm_high_value=False):
    if confirmed is not True:
        raise ValueError("Explicit user confirmation is required")
    if not idempotency_key or not isinstance(idempotency_key, str) or not idempotency_key.strip():
        raise ValueError("An idempotency key is required")
    idem_key = idempotency_key.strip()
    if len(idem_key) > 128:
        raise ValueError("Idempotency key is too long")

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute(
            "SELECT order_id FROM order_idempotency WHERE user_id=? AND idempotency_key=?",
            (user_id, idem_key),
        ).fetchone()
        if existing:
            result = _read_order_in_conn(conn, user_id, existing["order_id"])
            conn.commit()
            return result

        cart = _read_cart_in_conn(conn, user_id)
        if cart_version is not None and int(cart_version) != int(cart["version"]):
            raise ValueError("Cart changed since confirmation. Review the cart again.")
        if not cart["items"]:
            raise ValueError("Cart is empty")
        if address is not None:
            if not isinstance(address, str) or not address.strip():
                raise ValueError("A delivery address is required")
            eff_lat = lat if lat is not None else cart["lat"]
            eff_lng = lng if lng is not None else cart["lng"]
            if not _is_valid_number(eff_lat) or not _is_valid_number(eff_lng):
                raise ValueError("Valid finite delivery coordinates are required")
            if not (-90 <= float(eff_lat) <= 90 and -180 <= float(eff_lng) <= 180):
                raise ValueError("Delivery coordinates are outside valid ranges")
            conn.execute(
                "UPDATE carts SET address=?,lat=?,lng=? WHERE id=?",
                (address.strip(), float(eff_lat), float(eff_lng), cart["id"]),
            )
            cart["address"] = address.strip()
            cart["lat"] = float(eff_lat)
            cart["lng"] = float(eff_lng)

        restaurant_id, eta = _validate_cart_for_checkout(conn, user_id, cart)
        if _money(cart["total"]) > HIGH_VALUE_THRESHOLD and not confirm_high_value:
            raise ValueError(
                f"Order total Rs.{cart['total']:.2f} exceeds Rs.{float(HIGH_VALUE_THRESHOLD):.2f}. "
                "Explicit high-value confirmation is required."
            )
        order_id = _create_order_in_conn(conn, user_id, cart, restaurant_id, eta, idem_key)
        _invalidate_pending_proposals(conn, user_id)
        result = _read_order_in_conn(conn, user_id, order_id)
        conn.commit()
        return result
    except sqlite3.IntegrityError:
        conn.rollback()
        retry = get_db()
        try:
            existing = retry.execute(
                "SELECT order_id FROM order_idempotency WHERE user_id=? AND idempotency_key=?",
                (user_id, idem_key),
            ).fetchone()
            if existing:
                return _read_order_in_conn(retry, user_id, existing["order_id"])
            raise
        finally:
            retry.close()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_order(user_id, order_id):
    conn = get_db()
    try:
        return _read_order_in_conn(conn, user_id, order_id)
    finally:
        conn.close()


def list_orders(user_id):
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
        return [row_dict(r) for r in rows]
    finally:
        conn.close()


def cancel_order(user_id, order_id):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM orders WHERE id=? AND user_id=?",
            (order_id, user_id),
        ).fetchone()
        if not row:
            raise LookupError("Order not found")
        cur = conn.execute(
            "UPDATE orders SET status='cancelled' WHERE id=? AND user_id=? AND status IN ('confirmed','preparing')",
            (order_id, user_id),
        )
        if cur.rowcount == 0:
            raise ValueError("Order can no longer be cancelled")
        result = _read_order_in_conn(conn, user_id, order_id)
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


VALID_TRANSITIONS = {
    "confirmed": {"preparing", "cancelled"},
    "preparing": {"out_for_delivery", "cancelled"},
    "out_for_delivery": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


def advance_order_status(user_id, order_id, status):
    if status not in VALID_TRANSITIONS:
        raise ValueError("Invalid order status")
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM orders WHERE id=? AND user_id=?",
            (order_id, user_id),
        ).fetchone()
        if not row:
            raise LookupError("Order not found")
        current = row["status"]
        if status not in VALID_TRANSITIONS.get(current, set()):
            raise ValueError(f"Cannot transition order from '{current}' to '{status}'")
        conn.execute(
            "UPDATE orders SET status=? WHERE id=? AND user_id=?",
            (status, order_id, user_id),
        )
        result = _read_order_in_conn(conn, user_id, order_id)
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
