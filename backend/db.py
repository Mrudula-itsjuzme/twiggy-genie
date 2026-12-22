import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.getenv("TWIGGY_DB_PATH", str(Path(__file__).resolve().parent.parent / "twiggy.db")))


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        diet TEXT DEFAULT 'none',
        allergens TEXT DEFAULT '[]',
        city TEXT,
        lat REAL,
        lng REAL,
        token TEXT UNIQUE
    );
    CREATE TABLE IF NOT EXISTS restaurants (
        id TEXT PRIMARY KEY, name TEXT, city TEXT, cuisine TEXT, description TEXT,
        lat REAL, lng REAL, rating REAL, open_hours TEXT, is_open INTEGER,
        price_band INTEGER
    );
    CREATE TABLE IF NOT EXISTS dishes (
        id TEXT PRIMARY KEY, restaurant_id TEXT, name TEXT, veg_type TEXT,
        jain_friendly INTEGER, spice_level INTEGER, allergens TEXT, price REAL,
        prep_minutes INTEGER, rating REAL,
        FOREIGN KEY(restaurant_id) REFERENCES restaurants(id)
    );
    CREATE TABLE IF NOT EXISTS carts (
        id TEXT PRIMARY KEY, user_id INTEGER NOT NULL,
        address TEXT, lat REAL, lng REAL, version INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS cart_items (
        cart_id TEXT NOT NULL, dish_id TEXT NOT NULL, quantity INTEGER NOT NULL,
        PRIMARY KEY(cart_id, dish_id),
        FOREIGN KEY(cart_id) REFERENCES carts(id),
        FOREIGN KEY(dish_id) REFERENCES dishes(id)
    );
    CREATE TABLE IF NOT EXISTS orders (
        id TEXT PRIMARY KEY, user_id INTEGER NOT NULL,
        cart_id TEXT, restaurant_id TEXT, status TEXT, subtotal REAL,
        delivery_fee REAL, tax REAL, total REAL, address TEXT,
        delivery_eta INTEGER, created_at TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS order_items (
        order_id TEXT NOT NULL, dish_id TEXT NOT NULL, quantity INTEGER,
        unit_price REAL,
        FOREIGN KEY(order_id) REFERENCES orders(id)
    );
    CREATE TABLE IF NOT EXISTS conversations (
        id TEXT PRIMARY KEY, user_id INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS conversation_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id TEXT NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(conversation_id) REFERENCES conversations(id)
    );
    CREATE TABLE IF NOT EXISTS order_idempotency (
        user_id INTEGER NOT NULL,
        idempotency_key TEXT NOT NULL,
        order_id TEXT NOT NULL,
        PRIMARY KEY(user_id, idempotency_key),
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(order_id) REFERENCES orders(id)
    );
    """)
    cart_columns = {row["name"] for row in conn.execute("PRAGMA table_info(carts)").fetchall()}
    if "version" not in cart_columns:
        conn.execute("ALTER TABLE carts ADD COLUMN version INTEGER NOT NULL DEFAULT 0")
    conn.commit()
    conn.close()
