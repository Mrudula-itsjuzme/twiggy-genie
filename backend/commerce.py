import json
import math
import secrets
import uuid
import threading
from datetime import datetime, timezone

from .db import get_db

ORDER_LOCK = threading.RLock()


def row_dict(row):
    return dict(row) if row else None


def list_restaurants(city=None, cuisine=None, open_only=False, min_rating=None):
    conn = get_db()
    clauses, params = [], []
    if city:
        clauses.append("city = ?"); params.append(city)
    if cuisine:
        clauses.append("cuisine = ?"); params.append(cuisine)
    if open_only:
        clauses.append("is_open = 1")
    if min_rating is not None:
        clauses.append("rating >= ?"); params.append(float(min_rating))
    sql = "SELECT * FROM restaurants"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY rating DESC, id"
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [row_dict(r) for r in rows]


def get_restaurant(restaurant_id):
    conn = get_db()
    r = conn.execute("SELECT * FROM restaurants WHERE id=?", (restaurant_id,)).fetchone()
    conn.close()
    return row_dict(r)


def get_menu(restaurant_id, diet=None, allergens=None, jain=False, vegetarian=False,
             max_price=None, spice_level=None):
    conn = get_db()
    r = conn.execute("SELECT * FROM restaurants WHERE id=?", (restaurant_id,)).fetchone()
    if not r:
        conn.close()
        raise LookupError("Restaurant not found")
    rows = conn.execute("SELECT * FROM dishes WHERE restaurant_id=? ORDER BY rating DESC, id",
                        (restaurant_id,)).fetchall()
    conn.close()
    result = []
    for row in rows:
        d = row_dict(row)
        d["jain_friendly"] = bool(d["jain_friendly"])
        d["allergens"] = json.loads(d["allergens"])
        if diet in ("veg", "vegetarian") and d["veg_type"] != "veg":
            continue
        if vegetarian and d["veg_type"] != "veg":
            continue
        if jain and not d["jain_friendly"]:
            continue
        if max_price is not None and d["price"] > float(max_price):
            continue
        if spice_level is not None and d["spice_level"] < int(spice_level):
            continue
        if allergens:
            bad = {str(a).lower() for a in allergens}
            if bad.intersection({str(a).lower() for a in d["allergens"]}):
                continue
        result.append(d)
    return {"restaurant": row_dict(r), "dishes": result}


def search_dishes(city=None, query=None, diet=None, allergens=None, jain=False,
                  max_price=None, spice_level=None, limit=25):
    conn = get_db()
    sql = """
    SELECT d.*, r.name restaurant_name, r.city, r.is_open
    FROM dishes d JOIN restaurants r ON r.id=d.restaurant_id
    WHERE 1=1
    """
    params = []
    if city:
        sql += " AND r.city=?"; params.append(city)
    if query:
        sql += " AND d.name LIKE ?"; params.append(f"%{query}%")
    if max_price is not None:
        sql += " AND d.price<=?"; params.append(float(max_price))
    if spice_level is not None:
        sql += " AND d.spice_level>=?"; params.append(int(spice_level))
    if diet in ("veg", "vegetarian"):
        sql += " AND d.veg_type='veg'"
    if jain or diet == "jain":
        sql += " AND d.jain_friendly=1"
    sql += " ORDER BY d.rating DESC, d.id LIMIT ?"
    params.append(max(1, min(int(limit), 100)))
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    out = []
    bad = {str(a).lower() for a in (allergens or [])}
    for row in rows:
        d = row_dict(row)
        d["jain_friendly"] = bool(d["jain_friendly"])
        d["allergens"] = json.loads(d["allergens"])
        if bad.intersection({str(a).lower() for a in d["allergens"]}):
            continue
        out.append(d)
    return out


def travel_minutes(lat1, lng1, lat2, lng2):
    # Haversine distance with a fixed 24 km/h Indian urban-traffic average.
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    km = 2 * radius * math.asin(min(1, math.sqrt(a)))
    return max(5, math.ceil(km / 24 * 60))


def delivery_eta(dish_ids, lat, lng):
    conn = get_db()
    ids = list(dict.fromkeys(dish_ids))
    if not ids:
        conn.close()
        raise ValueError("At least one dish is required")
    placeholders = ",".join("?" for _ in ids)
    rows = conn.execute(
        f"""SELECT d.prep_minutes, r.lat, r.lng FROM dishes d
        JOIN restaurants r ON r.id=d.restaurant_id WHERE d.id IN ({placeholders})""",
        ids,
    ).fetchall()
    if len(rows) != len(ids):
        conn.close()
        raise LookupError("One or more dishes were not found")
    prep = max(r["prep_minutes"] for r in rows)
    travel = max(travel_minutes(r["lat"], r["lng"], lat, lng) for r in rows)
    conn.close()
    return {"prep_minutes": prep, "travel_minutes": travel, "eta_minutes": prep + travel}


def ensure_cart(user_id):
    conn = get_db()
    row = conn.execute("SELECT id FROM carts WHERE user_id=?", (user_id,)).fetchone()
    if row:
        cart_id = row["id"]
    else:
        cart_id = str(uuid.uuid4())
        conn.execute("INSERT INTO carts(id,user_id) VALUES (?,?)", (cart_id, user_id))
        conn.commit()
    conn.close()
    return cart_id


def get_cart(user_id):
    conn = get_db()
    cart_id = ensure_cart(user_id)
    cart = conn.execute("SELECT * FROM carts WHERE id=?", (cart_id,)).fetchone()
    rows = conn.execute("""
        SELECT ci.dish_id, ci.quantity, d.name, d.price, d.restaurant_id,
               d.veg_type, d.jain_friendly, d.allergens, d.prep_minutes
        FROM cart_items ci JOIN dishes d ON d.id=ci.dish_id
        WHERE ci.cart_id=? ORDER BY ci.dish_id
    """, (cart_id,)).fetchall()
    conn.close()
    items = []
    for r in rows:
        d = row_dict(r)
        d["allergens"] = json.loads(d["allergens"])
        d["jain_friendly"] = bool(d["jain_friendly"])
        d["line_total"] = round(d["price"] * d["quantity"], 2)
        items.append(d)
    pricing = calculate_pricing(items)
    return {"id": cart_id, "user_id": user_id, "version": cart["version"],
            "address": cart["address"], "lat": cart["lat"], "lng": cart["lng"],
            "items": items, **pricing}


def calculate_pricing(items):
    subtotal = round(sum(float(i["price"]) * int(i["quantity"]) for i in items), 2)
    delivery_fee = 40.0 if subtotal > 0 else 0.0
    tax = round(subtotal * 0.05, 2)
    total = round(subtotal + delivery_fee + tax, 2)
    return {"subtotal": subtotal, "delivery_fee": delivery_fee, "tax": tax, "total": total}


def add_to_cart(user_id, dish_id, quantity=1):
    if not isinstance(quantity, int) or quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be an integer between 1 and 20")
    conn = get_db()
    dish = conn.execute("""
        SELECT d.*, r.is_open FROM dishes d JOIN restaurants r ON r.id=d.restaurant_id
        WHERE d.id=?""", (dish_id,)).fetchone()
    if not dish:
        conn.close()
        raise LookupError("Dish not found")
    if not dish["is_open"]:
        conn.close()
        raise ValueError("Restaurant is closed")
    cart_id = ensure_cart(user_id)
    existing = conn.execute("SELECT quantity FROM cart_items WHERE cart_id=? AND dish_id=?",
                            (cart_id, dish_id)).fetchone()
    if existing:
        new_qty = existing["quantity"] + quantity
        if new_qty > 20:
            conn.close()
            raise ValueError("Quantity cannot exceed 20")
        conn.execute("UPDATE cart_items SET quantity=? WHERE cart_id=? AND dish_id=?",
                     (new_qty, cart_id, dish_id))
    else:
        conn.execute("INSERT INTO cart_items(cart_id,dish_id,quantity) VALUES (?,?,?)",
                     (cart_id, dish_id, quantity))
    conn.execute("UPDATE carts SET version=version+1 WHERE id=?", (cart_id,))
    conn.commit()
    conn.close()
    return get_cart(user_id)


def update_cart_item(user_id, dish_id, quantity):
    if not isinstance(quantity, int) or quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be an integer between 1 and 20")
    conn = get_db()
    cart_id = ensure_cart(user_id)
    cur = conn.execute("UPDATE cart_items SET quantity=? WHERE cart_id=? AND dish_id=?",
                       (quantity, cart_id, dish_id))
    if cur.rowcount == 0:
        conn.close()
        raise LookupError("Dish is not in cart")
    conn.execute("UPDATE carts SET version=version+1 WHERE id=?", (cart_id,))
    conn.commit()
    conn.close()
    return get_cart(user_id)


def remove_from_cart(user_id, dish_id):
    conn = get_db()
    cart_id = ensure_cart(user_id)
    conn.execute("DELETE FROM cart_items WHERE cart_id=? AND dish_id=?", (cart_id, dish_id))
    conn.execute("UPDATE carts SET version=version+1 WHERE id=?", (cart_id,))
    conn.commit()
    conn.close()
    return get_cart(user_id)


def set_cart_address(user_id, address, lat, lng):
    if not isinstance(address, str) or not address.strip():
        raise ValueError("A delivery address is required")
    if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)):
        raise ValueError("Valid delivery coordinates are required")
    if not (-90 <= float(lat) <= 90 and -180 <= float(lng) <= 180):
        raise ValueError("Delivery coordinates are outside valid ranges")
    conn = get_db()
    cart_id = ensure_cart(user_id)
    conn.execute("UPDATE carts SET address=?,lat=?,lng=?,version=version+1 WHERE id=?",
                 (address.strip(), float(lat), float(lng), cart_id))
    conn.commit()
    conn.close()
    return get_cart(user_id)


def place_order(user_id, confirmed=False, address=None, lat=None, lng=None,
                cart_version=None, idempotency_key=None):
    with ORDER_LOCK:
        if not confirmed:
            raise ValueError("Explicit user confirmation is required")
        if not idempotency_key:
            raise ValueError("An idempotency key is required")
        conn = get_db()
        existing = conn.execute(
            "SELECT order_id FROM order_idempotency WHERE user_id=? AND idempotency_key=?",
            (user_id, idempotency_key),
        ).fetchone()
        if existing:
            order_id = existing["order_id"]
            conn.close()
            return get_order(user_id, order_id)
        cart = get_cart(user_id)
        if cart_version is not None and int(cart_version) != int(cart["version"]):
            raise ValueError("Cart changed since confirmation. Review the cart again.")
        if not cart["items"]:
            conn.close()
            raise ValueError("Cart is empty")
        restaurant_ids = {i["restaurant_id"] for i in cart["items"]}
        if len(restaurant_ids) != 1:
            raise ValueError("Cart must contain dishes from exactly one restaurant")
        restaurant_id = next(iter(restaurant_ids))
        conn = get_db()
        restaurant = conn.execute("SELECT * FROM restaurants WHERE id=?", (restaurant_id,)).fetchone()
        if not restaurant or not restaurant["is_open"]:
            conn.close()
            raise ValueError("Restaurant is closed")
        if address:
            conn.execute("UPDATE carts SET address=?,lat=?,lng=? WHERE id=?", (
                address, lat, lng, cart["id"]))
            conn.commit()
            cart = get_cart(user_id)
        if not cart["address"] or cart["lat"] is None or cart["lng"] is None:
            conn.close()
            raise ValueError("A delivery address and coordinates are required")
        eta = delivery_eta([i["dish_id"] for i in cart["items"]],
                           float(cart["lat"]), float(cart["lng"]))
        order_id = "ORD-" + uuid.uuid4().hex[:12].upper()
        created = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """INSERT INTO orders(id,user_id,cart_id,restaurant_id,status,subtotal,delivery_fee,tax,total,address,delivery_eta,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (order_id, user_id, cart["id"], restaurant_id, "confirmed", cart["subtotal"],
             cart["delivery_fee"], cart["tax"], cart["total"], cart["address"],
             eta["eta_minutes"], created),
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
        conn.commit()
        conn.close()
        return get_order(user_id, order_id)


def get_order(user_id, order_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM orders WHERE id=? AND user_id=?", (order_id, user_id)).fetchone()
    if not row:
        conn.close()
        raise LookupError("Order not found")
    items = conn.execute(
        "SELECT oi.*, d.name FROM order_items oi JOIN dishes d ON d.id=oi.dish_id WHERE oi.order_id=?",
        (order_id,),
    ).fetchall()
    conn.close()
    return {"order": row_dict(row), "items": [row_dict(i) for i in items]}


def list_orders(user_id):
    conn = get_db()
    rows = conn.execute("SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC", (user_id,)).fetchall()
    conn.close()
    return [row_dict(r) for r in rows]


def cancel_order(user_id, order_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM orders WHERE id=? AND user_id=?", (order_id, user_id)).fetchone()
    if not row:
        conn.close()
        raise LookupError("Order not found")
    if row["status"] not in ("confirmed", "preparing"):
        conn.close()
        raise ValueError("Order can no longer be cancelled")
    conn.execute("UPDATE orders SET status='cancelled' WHERE id=? AND user_id=?", (order_id, user_id))
    conn.commit()
    conn.close()
    return get_order(user_id, order_id)


def advance_order_status(user_id, order_id, status):
    allowed = {"confirmed", "preparing", "out_for_delivery", "delivered", "cancelled"}
    if status not in allowed:
        raise ValueError("Invalid order status")
    conn = get_db()
    row = conn.execute("SELECT * FROM orders WHERE id=? AND user_id=?", (order_id, user_id)).fetchone()
    if not row:
        conn.close()
        raise LookupError("Order not found")
    if row["status"] == "cancelled":
        conn.close()
        raise ValueError("Cancelled orders cannot change status")
    conn.execute("UPDATE orders SET status=? WHERE id=? AND user_id=?", (status, order_id, user_id))
    conn.commit()
    conn.close()
    return get_order(user_id, order_id)
