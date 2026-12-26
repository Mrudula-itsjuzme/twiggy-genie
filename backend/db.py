import os
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "twiggy.db"
DB_PATH = Path(os.getenv("TWIGGY_DB_PATH", str(DEFAULT_DB_PATH)))


def get_db_path() -> Path:
    env_path = os.getenv("TWIGGY_DB_PATH")
    if env_path:
        return Path(env_path)
    return DB_PATH


def get_db():
    conn = sqlite3.connect(get_db_path(), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def init_db():
    path = get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = get_db()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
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
            id TEXT PRIMARY KEY, user_id INTEGER UNIQUE NOT NULL,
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
            delivery_eta INTEGER, created_at TEXT, proposal_id TEXT,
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
        CREATE TABLE IF NOT EXISTS checkout_proposals (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            cart_id TEXT NOT NULL,
            cart_version INTEGER NOT NULL,
            restaurant_id TEXT NOT NULL,
            items_json TEXT NOT NULL,
            subtotal REAL NOT NULL,
            delivery_fee REAL NOT NULL,
            tax REAL NOT NULL,
            total REAL NOT NULL,
            address TEXT NOT NULL,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            delivery_eta INTEGER NOT NULL,
            requires_high_value_confirm INTEGER NOT NULL DEFAULT 0,
            high_value_confirmed INTEGER NOT NULL DEFAULT 0,
            idempotency_key TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            order_id TEXT,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(cart_id) REFERENCES carts(id)
        );
        CREATE INDEX IF NOT EXISTS idx_orders_user_id ON orders(user_id);
        CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON conversations(user_id);
        CREATE INDEX IF NOT EXISTS idx_proposals_user_status ON checkout_proposals(user_id, status);
        """)
        cart_columns = {row["name"] for row in conn.execute("PRAGMA table_info(carts)").fetchall()}
        if "version" not in cart_columns:
            conn.execute("ALTER TABLE carts ADD COLUMN version INTEGER NOT NULL DEFAULT 0")
        order_columns = {row["name"] for row in conn.execute("PRAGMA table_info(orders)").fetchall()}
        if "proposal_id" not in order_columns:
            conn.execute("ALTER TABLE orders ADD COLUMN proposal_id TEXT")
        conn.commit()
    finally:
        conn.close()
