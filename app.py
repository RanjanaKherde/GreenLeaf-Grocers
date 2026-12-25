
from flask import Flask, render_template, request, redirect, url_for, session, flash,Response
from datetime import datetime
import csv
from io import StringIO
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection, init_db

app = Flask(__name__)
app.secret_key = "greenleaf_secret_key_2026"


def create_default_users():
    conn = get_db_connection()

    users = [
        ("admin", generate_password_hash("admin123"), "admin"),
        ("cashier", generate_password_hash("cashier123"), "cashier")
    ]

    for username, password_hash, role in users:
        conn.execute(
            """INSERT OR IGNORE INTO users
            (username, password_hash, role)
            VALUES (?, ?, ?)""",
            (username, password_hash, role)
        )

    conn.commit()
    conn.close()


@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))

@app.route("/home")
def home_page():
    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template("index.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            return redirect(url_for("dashboard"))

        flash("Invalid username or password!")

    return render_template("login.html")



@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    total_products = conn.execute(
        "SELECT COUNT(*) FROM products"
    ).fetchone()[0]

    total_revenue = conn.execute(
        "SELECT COALESCE(SUM(total_amount), 0) FROM sales"
    ).fetchone()[0]

    total_sales = conn.execute(
        "SELECT COUNT(*) FROM sales"
    ).fetchone()[0]

    low_stock_count = conn.execute(
        "SELECT COUNT(*) FROM products WHERE stock_qty <= reorder_level"
    ).fetchone()[0]

    low_stock_products = conn.execute(
        "SELECT * FROM products WHERE stock_qty <= reorder_level"
    ).fetchall()

    today = datetime.now().strftime("%Y-%m-%d")

    expiry_products = conn.execute("""
        SELECT * FROM products
        WHERE date(expiry_date) >= date(?)
        AND date(expiry_date) <= date(?, '+7 days')
        ORDER BY expiry_date ASC
    """, (today, today)).fetchall()

    # Daily Sales Chart Data
    daily_chart = conn.execute("""
        SELECT sale_date, SUM(total_amount) AS revenue
        FROM sales
        GROUP BY sale_date
        ORDER BY sale_date ASC
    """).fetchall()

    # Monthly Revenue Chart Data
    monthly_chart = conn.execute("""
        SELECT strftime('%Y-%m', sale_date) AS month,
               SUM(total_amount) AS revenue
        FROM sales
        GROUP BY month
        ORDER BY month ASC
    """).fetchall()

    # Top Selling Products Chart Data
    top_chart = conn.execute("""
        SELECT products.name,
               SUM(sale_items.quantity) AS total_quantity
        FROM sale_items
        JOIN products
        ON sale_items.product_id = products.product_id
        GROUP BY products.product_id
        ORDER BY total_quantity DESC
        LIMIT 5
    """).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        username=session["username"],
        role=session["role"],
        total_products=total_products,
        total_revenue=total_revenue,
        total_sales=total_sales,
        low_stock_count=low_stock_count,
        low_stock_products=low_stock_products,
        expiry_products=expiry_products,
        daily_chart=daily_chart,
        monthly_chart=monthly_chart,
        top_chart=top_chart
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/products")
def products():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] != "admin":
        return "Access Denied!"

    search = request.args.get("search", "").strip()

    conn = get_db_connection()

    products = conn.execute(
        """SELECT * FROM products
        WHERE name LIKE ? OR category LIKE ?
        ORDER BY product_id DESC""",
        (f"%{search}%", f"%{search}%")
    ).fetchall()

    conn.close()

    return render_template(
        "products.html",
        products=products
    )

@app.route("/products/edit/<int:product_id>", methods=["GET", "POST"])
def edit_product(product_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] != "admin":
        return "Access Denied!"

    conn = get_db_connection()

    product = conn.execute(
        "SELECT * FROM products WHERE product_id = ?",
        (product_id,)
    ).fetchone()

    if product is None:
        conn.close()
        return "Product Not Found!"

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        unit_price = float(request.form.get("unit_price", 0))
        stock_qty = int(request.form.get("stock_qty", 0))
        reorder_level = int(request.form.get("reorder_level", 10))
        expiry_date = request.form.get("expiry_date") or None

        if not name or not category:
            conn.close()
            return "Product name and category are required!"

        if unit_price < 0 or stock_qty < 0 or reorder_level < 0:
            conn.close()
            return "Invalid product details!"

        conn.execute(
            """UPDATE products
            SET name = ?, category = ?, unit_price = ?,
                stock_qty = ?, reorder_level = ?, expiry_date = ?
            WHERE product_id = ?""",
            (name, category, unit_price, stock_qty,
             reorder_level, expiry_date, product_id)
        )

        conn.commit()
        conn.close()

        return redirect(url_for("products"))

    conn.close()

    return render_template("edit_product.html", product=product)
@app.route("/products/add", methods=["POST"])
def add_product():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] != "admin":
        return "Access Denied!"

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()

    try:
        unit_price = float(request.form.get("unit_price", 0))
        stock_qty = int(request.form.get("stock_qty", 0))
        reorder_level = int(request.form.get("reorder_level", 10))
    except ValueError:
        return "Invalid product details!"

    expiry_date = request.form.get("expiry_date") or None

    if not name or not category:
        return "Product name and category are required!"

    if unit_price < 0 or stock_qty < 0 or reorder_level < 0:
        return "Invalid product details!"

    conn = get_db_connection()

    conn.execute(
        """INSERT INTO products
        (name, category, unit_price, stock_qty, reorder_level, expiry_date)
        VALUES (?, ?, ?, ?, ?, ?)""",
        (name, category, unit_price, stock_qty, reorder_level, expiry_date)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("products"))


@app.route("/products/delete/<int:product_id>", methods=["POST"])
def delete_product(product_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] != "admin":
        return "Access Denied!"

    conn = get_db_connection()

    conn.execute(
        "DELETE FROM products WHERE product_id = ?",
        (product_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("products"))


@app.route("/billing", methods=["GET", "POST"])
def billing():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if "cart" not in session:
        session["cart"] = {}

    if request.method == "POST":
        product_id = request.form.get("product_id")
        quantity = request.form.get("quantity")

        try:
            product_id = int(product_id)
            quantity = int(quantity)

            if quantity <= 0:
                flash("Quantity must be greater than zero.")
            else:
                conn = get_db_connection()
                product = conn.execute(
                    "SELECT * FROM products WHERE product_id = ?",
                    (product_id,)
                ).fetchone()
                conn.close()

                if product is None:
                    flash("Product not found.")
                elif quantity > product["stock_qty"]:
                    flash("Not enough stock available.")
                else:
                    cart = session["cart"]
                    current_qty = cart.get(str(product_id), 0)

                    if current_qty + quantity > product["stock_qty"]:
                        flash("Not enough stock available.")
                    else:
                        cart[str(product_id)] = current_qty + quantity
                        session["cart"] = cart
                        session.modified = True
                        flash("Product added to cart successfully!")

        except (ValueError, TypeError):
            flash("Please enter valid product and quantity.")

        return redirect(url_for("billing"))

    conn = get_db_connection()

    products = conn.execute(
        "SELECT * FROM products WHERE stock_qty > 0 ORDER BY name"
    ).fetchall()

    cart_items = []
    total_amount = 0

    for product_id, quantity in session["cart"].items():
        item = conn.execute(
            "SELECT * FROM products WHERE product_id = ?",
            (int(product_id),)
        ).fetchone()

        if item:
            subtotal = item["unit_price"] * quantity
            total_amount += subtotal

            cart_items.append({
                "name": item["name"],
                "quantity": quantity,
                "price": item["unit_price"],
                "subtotal": subtotal
            })

    conn.close()

    return render_template(
        "billing.html",
        products=products,
        cart_items=cart_items,
        total_amount=total_amount
    )

    
@app.route("/generate_bill", methods=["POST"])
def generate_bill():
    if "user_id" not in session:
        return redirect(url_for("login"))

    cart = session.get("cart", {})

    if not cart:
        flash("Your cart is empty!")
        return redirect(url_for("billing"))

    conn = get_db_connection()

    try:
        conn.execute("BEGIN")

        total_amount = 0
        bill_items = []

        for product_id, quantity in cart.items():
            product = conn.execute(
                "SELECT * FROM products WHERE product_id = ?",
                (int(product_id),)
            ).fetchone()

            if product is None:
                raise ValueError("Product not found!")

            if quantity <= 0 or quantity > product["stock_qty"]:
                raise ValueError(
                    f"Insufficient stock for {product['name']}!"
                )

            subtotal = product["unit_price"] * quantity
            total_amount += subtotal

            bill_items.append({
                "product_id": product["product_id"],
                "quantity": quantity,
                "price": product["unit_price"]
            })

        now = datetime.now()

        cursor = conn.execute(
            """INSERT INTO sales
            (sale_date, sale_time, user_id, total_amount)
            VALUES (?, ?, ?, ?)""",
            (
                now.strftime("%Y-%m-%d"),
                now.strftime("%H:%M:%S"),
                session["user_id"],
                total_amount
            )
        )

        sale_id = cursor.lastrowid

        for item in bill_items:
            conn.execute(
                """INSERT INTO sale_items
                (sale_id, product_id, quantity, price)
                VALUES (?, ?, ?, ?)""",
                (
                    sale_id,
                    item["product_id"],
                    item["quantity"],
                    item["price"]
                )
            )

            conn.execute(
                """UPDATE products
                SET stock_qty = stock_qty - ?
                WHERE product_id = ?""",
                (item["quantity"], item["product_id"])
            )

        conn.commit()

        session["cart"] = {}
        session.modified = True

        flash(f"Bill generated successfully! Bill ID: {sale_id}")

    except (ValueError, TypeError) as error:
        conn.rollback()
        flash(str(error))

    except Exception:
        conn.rollback()
        flash("Something went wrong while generating the bill.")

    finally:
        conn.close()

    return redirect(url_for("billing"))
@app.route("/reports")
def reports():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] != "admin":
        return "Access Denied!"

    conn = get_db_connection()

    daily_sales = conn.execute("""
        SELECT sale_date, SUM(total_amount) AS revenue,
               COUNT(*) AS total_bills
        FROM sales
        GROUP BY sale_date
        ORDER BY sale_date DESC
    """).fetchall()

    monthly_sales = conn.execute("""
        SELECT strftime('%Y-%m', sale_date) AS month,
               SUM(total_amount) AS revenue
        FROM sales
        GROUP BY month
        ORDER BY month DESC
    """).fetchall()

    top_products = conn.execute("""
        SELECT products.name,
               SUM(sale_items.quantity) AS total_quantity,
               SUM(sale_items.quantity * sale_items.price) AS revenue
        FROM sale_items
        JOIN products
        ON sale_items.product_id = products.product_id
        GROUP BY products.product_id
        ORDER BY total_quantity DESC
        LIMIT 10
    """).fetchall()

    conn.close()

    return render_template(
        "reports.html",
        daily_sales=daily_sales,
        monthly_sales=monthly_sales,
        top_products=top_products
    )

# CSV EXPORT ROUTE
@app.route("/export_reports")
def export_reports():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] != "admin":
        return "Access Denied!"

    conn = get_db_connection()

    sales = conn.execute("""
        SELECT
            sales.sale_date,
            sales.sale_time,
            products.name,
            sale_items.quantity,
            sale_items.price,
            (sale_items.quantity * sale_items.price) AS subtotal
        FROM sales
        JOIN sale_items ON sales.sale_id = sale_items.sale_id
        JOIN products ON sale_items.product_id = products.product_id
        ORDER BY sales.sale_id DESC
    """).fetchall()

    conn.close()

    output = StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Date", "Time", "Product",
        "Quantity", "Price", "Subtotal"
    ])

    for sale in sales:
        writer.writerow([
            sale["sale_date"],
            sale["sale_time"],
            sale["name"],
            sale["quantity"],
            sale["price"],
            sale["subtotal"]
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=greenleaf_sales_report.csv"
        }
    )


if __name__ == "__main__":
    init_db()
    create_default_users()
    app.run(debug=True)



