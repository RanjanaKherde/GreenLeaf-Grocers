
import sqlite3
from pathlib import Path

DATABASE = Path(__file__).resolve().parent / "greenleaf.db"


def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db_connection()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin', 'cashier'))
        );

        CREATE TABLE IF NOT EXISTS products (
            product_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit_price REAL NOT NULL CHECK(unit_price >= 0),
            stock_qty INTEGER NOT NULL CHECK(stock_qty >= 0),
            reorder_level INTEGER NOT NULL DEFAULT 10,
            expiry_date TEXT
        );

        CREATE TABLE IF NOT EXISTS suppliers (
            supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT,
            email TEXT
        );

        CREATE TABLE IF NOT EXISTS sales (
            sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_date TEXT NOT NULL,
            sale_time TEXT NOT NULL,
            user_id INTEGER,
            total_amount REAL NOT NULL CHECK(total_amount >= 0),
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS sale_items (
            sale_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            price REAL NOT NULL CHECK(price >= 0),
            FOREIGN KEY (sale_id) REFERENCES sales(sale_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
    """)
    # Add discount columns if they do not exist
    columns = [
        row["name"]
        for row in conn.execute("PRAGMA table_info(sales)").fetchall()
    ]

    if "discount_percent" not in columns:
        conn.execute(
            "ALTER TABLE sales ADD COLUMN discount_percent REAL NOT NULL DEFAULT 0"
        )

    if "discount_amount" not in columns:
        conn.execute(
            "ALTER TABLE sales ADD COLUMN discount_amount REAL NOT NULL DEFAULT 0"
        )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("GreenLeaf Database Created Successfully!")
