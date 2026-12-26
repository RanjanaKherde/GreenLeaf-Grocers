
import random
from datetime import datetime, timedelta
from database import get_db_connection, init_db

random.seed(42)

PRODUCTS = [
    ("Rice", "Grains", 65),
    ("Wheat", "Grains", 45),
    ("Sugar", "Grocery", 44),
    ("Cooking Oil", "Oil", 150),
    ("Toor Dal", "Pulses", 160),
    ("Moong Dal", "Pulses", 120),
    ("Chana Dal", "Pulses", 90),
    ("Masoor Dal", "Pulses", 100),
    ("Milk", "Dairy", 30),
    ("Curd", "Dairy", 40),
    ("Butter", "Dairy", 55),
    ("Cheese", "Dairy", 100),
    ("Tea Powder", "Beverages", 120),
    ("Coffee", "Beverages", 180),
    ("Salt", "Grocery", 20),
    ("Biscuits", "Snacks", 25),
    ("Bread", "Bakery", 35),
    ("Noodles", "Snacks", 15),
    ("Soap", "Personal Care", 35),
    ("Shampoo", "Personal Care", 110),
    ("Toothpaste", "Personal Care", 60),
    ("Detergent", "Cleaning", 90),
    ("Dishwash Liquid", "Cleaning", 80),
    ("Floor Cleaner", "Cleaning", 120),
    ("Tomato Ketchup", "Grocery", 75),
    ("Jam", "Grocery", 90),
    ("Honey", "Grocery", 160),
    ("Peanut Butter", "Grocery", 180),
    ("Corn Flakes", "Breakfast", 140),
    ("Oats", "Breakfast", 110),
    ("Almonds", "Dry Fruits", 250),
    ("Cashews", "Dry Fruits", 300),
    ("Raisins", "Dry Fruits", 130),
    ("Peanuts", "Dry Fruits", 90),
    ("Potato Chips", "Snacks", 20),
    ("Chocolate", "Snacks", 40),
    ("Soft Drink", "Beverages", 45),
    ("Fruit Juice", "Beverages", 60),
    ("Mineral Water", "Beverages", 20),
    ("Green Peas", "Frozen Food", 80),
    ("Corn", "Frozen Food", 70),
    ("Garlic", "Vegetables", 50),
    ("Onion", "Vegetables", 40),
    ("Potato", "Vegetables", 30),
    ("Tomato", "Vegetables", 35),
    ("Apple", "Fruits", 120),
    ("Banana", "Fruits", 50),
    ("Orange", "Fruits", 80),
    ("Mango Juice", "Beverages", 90),
    ("Washing Soap", "Cleaning", 30),
    ("Handwash", "Personal Care", 65),
    ("Spices", "Masala", 55),
    ("Turmeric Powder", "Masala", 45),
    ("Chilli Powder", "Masala", 60),
    ("Coriander Powder", "Masala", 50),
]

def seed_products(conn):
    for name, category, price in PRODUCTS:
        exists = conn.execute(
            "SELECT product_id FROM products WHERE name = ?",
            (name,)
        ).fetchone()

        if not exists:
            conn.execute("""
                INSERT INTO products
                (name, category, unit_price, stock_qty,
                 reorder_level, expiry_date)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                name,
                category,
                price,
                random.randint(50, 150),
                10,
                (datetime.now() + timedelta(days=random.randint(30, 365))).strftime("%Y-%m-%d")
            ))

def seed_sales(conn):
    users = conn.execute(
        "SELECT user_id FROM users"
    ).fetchall()

    products = conn.execute(
        "SELECT product_id, unit_price, stock_qty FROM products"
    ).fetchall()

    if not users or not products:
        raise Exception("Users or products not found.")

    existing_sales = conn.execute(
        "SELECT COUNT(*) FROM sales"
    ).fetchone()[0]

    if existing_sales >= 500:
        print("500 or more sales already exist. Skipping sales generation.")
        return

    user_ids = [user["user_id"] for user in users]

    start_date = datetime.now() - timedelta(days=180)

    for _ in range(500 - existing_sales):
        sale_date = start_date + timedelta(
            days=random.randint(0, 180)
        )

        sale_time = (
            datetime.min + timedelta(
                seconds=random.randint(0, 86399)
            )
        ).strftime("%H:%M:%S")

        selected_products = random.sample(
            list(products),
            k=random.randint(1, 4)
        )

        items = []
        total = 0

        for product in selected_products:
            quantity = random.randint(1, 3)
            price = product["unit_price"]
            subtotal = quantity * price
            items.append((product["product_id"], quantity, price))
            total += subtotal

        cursor = conn.execute("""
            INSERT INTO sales
            (sale_date, sale_time, user_id, total_amount)
            VALUES (?, ?, ?, ?)
        """, (
            sale_date.strftime("%Y-%m-%d"),
            sale_time,
            random.choice(user_ids),
            total
        ))

        sale_id = cursor.lastrowid

        for product_id, quantity, price in items:
            conn.execute("""
                INSERT INTO sale_items
                (sale_id, product_id, quantity, price)
                VALUES (?, ?, ?, ?)
            """, (sale_id, product_id, quantity, price))

def main():
    init_db()
    conn = get_db_connection()

    try:
        seed_products(conn)
        seed_sales(conn)
        conn.commit()
        print("Sample data generated successfully!")

        print("Products:", conn.execute(
            "SELECT COUNT(*) FROM products"
        ).fetchone()[0])

        print("Sales:", conn.execute(
            "SELECT COUNT(*) FROM sales"
        ).fetchone()[0])

    except Exception as error:
        conn.rollback()
        print("Error:", error)

    finally:
        conn.close()

if __name__ == "__main__":
    main()
