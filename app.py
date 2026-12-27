
from flask import Flask, render_template, request, redirect, url_for, session, flash,Response
from datetime import datetime
import csv
import os
from io import StringIO
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db_connection, init_db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "greenleaf_secret_key_2026")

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


init_db()
create_default_users()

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

@app.route("/add_supplier", methods=["POST"])
def add_supplier():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] != "admin":
        return "Access Denied!"

    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()

    if not name:
        return redirect(url_for("suppliers"))

    conn = get_db_connection()

    conn.execute(
        """
        INSERT INTO suppliers (name, phone, email)
        VALUES (?, ?, ?)
        """,
        (name, phone, email)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("suppliers"))

@app.route("/edit_supplier/<int:supplier_id>", methods=["GET", "POST"])
def edit_supplier(supplier_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] != "admin":
        return "Access Denied!"

    conn = get_db_connection()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()

        if not name:
            conn.close()
            return redirect(url_for("suppliers"))

        conn.execute(
            """
            UPDATE suppliers
            SET name = ?, phone = ?, email = ?
            WHERE supplier_id = ?
            """,
            (name, phone, email, supplier_id)
        )

        conn.commit()
        conn.close()

        return redirect(url_for("suppliers"))

    supplier = conn.execute(
        "SELECT * FROM suppliers WHERE supplier_id = ?",
        (supplier_id,)
    ).fetchone()

    conn.close()

    if supplier is None:
        return "Supplier not found!", 404

    return render_template("edit_supplier.html", supplier=supplier)

@app.route("/delete_supplier/<int:supplier_id>", methods=["POST"])
def delete_supplier(supplier_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] != "admin":
        return "Access Denied!"

    conn = get_db_connection()

    conn.execute(
        "DELETE FROM suppliers WHERE supplier_id = ?",
        (supplier_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("suppliers"))

@app.route("/suppliers")
def suppliers():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] != "admin":
        return "Access Denied!"

    conn = get_db_connection()

    suppliers = conn.execute(
        "SELECT * FROM suppliers ORDER BY supplier_id DESC"
    ).fetchall()

    conn.close()

    return render_template(
        "suppliers.html",
        suppliers=suppliers,
        username=session["username"],
        role=session["role"]
    )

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

    average_bill_value = conn.execute(
        "SELECT COALESCE(AVG(total_amount), 0) FROM sales"
    ).fetchone()[0]

    total_quantity_sold = conn.execute(
        "SELECT COALESCE(SUM(quantity), 0) FROM sale_items"
    ).fetchone()[0]

    current_stock = conn.execute(
        "SELECT COALESCE(SUM(stock_qty), 0) FROM products"
    ).fetchone()[0]

    total_stock_handled = total_quantity_sold + current_stock

    stock_turnover = (
        total_quantity_sold / total_stock_handled
        if total_stock_handled > 0
        else 0
    )
    top_category = conn.execute("""
        SELECT products.category,
               SUM(sale_items.quantity * sale_items.price) AS revenue
        FROM sale_items
        JOIN products
            ON sale_items.product_id = products.product_id
        GROUP BY products.category
        ORDER BY revenue DESC
        LIMIT 1
    """).fetchone()

    top_category_name = top_category["category"] if top_category else "N/A"

    top_category_revenue = top_category["revenue"] if top_category else 0

    top_category_share = (
        (top_category_revenue / total_revenue) * 100
        if total_revenue > 0
        else 0
    )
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
               SUM(sale_items.quantity) AS total_quantity,
               SUM(sale_items.quantity * sale_items.price) AS revenue
        FROM sale_items
        JOIN products
        ON sale_items.product_id = products.product_id
        GROUP BY products.product_id
    """).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        username=session["username"],
        role=session["role"],
        total_products=total_products,
        total_revenue=total_revenue,
        total_sales=total_sales,
        average_bill_value=average_bill_value,
        stock_turnover=stock_turnover,
        top_category_name=top_category_name,
        top_category_revenue=top_category_revenue,
        top_category_share=top_category_share,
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


@app.route("/products/import", methods=["POST"])
def import_products():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") != "admin":
        return "Access Denied!", 403

    file = request.files.get("file")
    print("CSV IMPORT ROUTE CALLED")
    print("FILE NAME:", file.filename if file else "No File")

    if not file or file.filename == "":
        flash("Please select a CSV file!")
        return redirect(url_for("products"))

    if not file.filename.lower().endswith(".csv"):
        flash("Only CSV files are allowed!")
        return redirect(url_for("products"))

    try:
        stream = file.stream.read().decode("utf-8-sig").splitlines()

        stream = [line for line in stream if line.strip()]

        reader = csv.DictReader(stream)

        print("CSV HEADERS:", reader.fieldnames)
        print("CSV CONTENT:", stream)

        required_columns = {
            "name", "category", "unit_price",
            "stock_qty", "reorder_level", "expiry_date"
        }

        if not reader.fieldnames or not required_columns.issubset(set(reader.fieldnames)):
            flash("Invalid CSV format! Please check column names.")
            return redirect(url_for("products"))

        conn = get_db_connection()
        imported_count = 0

        for row in reader:
            print("CSV ROW:", row)

            name = (row.get("name") or "").strip()
            category = (row.get("category") or "").strip()

            if not name or not category:
                continue

            unit_price = float(row["unit_price"])
            stock_qty = int(row["stock_qty"])
            reorder_level = int(row["reorder_level"])
            expiry_date = (row.get("expiry_date") or "").strip() or None

            if unit_price < 0 or stock_qty < 0 or reorder_level < 0:
                continue

            conn.execute("""
                INSERT INTO products
                (name, category, unit_price, stock_qty, reorder_level, expiry_date)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (name, category, unit_price, stock_qty, reorder_level, expiry_date))

            imported_count += 1

        conn.commit()
        conn.close()

        flash(f"{imported_count} products imported successfully!")

    except (ValueError, UnicodeDecodeError, csv.Error) as e:
            print("CSV Import Error:", e)
            flash(f"Invalid CSV data: {e}")
    except Exception as e:
            print("CSV Import Error:", e)
            flash(f"Import Error: {e}")

    return redirect(url_for("products"))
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

    discount_percent = session.get("discount_percent", 0)

    discount_amount = total_amount * discount_percent / 100
    final_amount = total_amount - discount_amount

    return render_template(
    "billing.html",
    products=products,
    cart_items=cart_items,
    total_amount=total_amount,
    discount_percent=discount_percent,
    discount_amount=discount_amount,
    final_amount=final_amount
)
@app.route("/set_discount", methods=["POST"])
def set_discount():
    if "user_id" not in session:
        return redirect(url_for("login"))

    try:
        discount_percent = float(request.form.get("discount_percent", 0))

        if not 0 <= discount_percent <= 50:
            flash("Discount must be between 0 and 50%.")
        else:
            session["discount_percent"] = discount_percent
            flash("Discount applied successfully!")

    except (ValueError, TypeError):
        flash("Please enter a valid discount percentage.")

    return redirect(url_for("billing"))
    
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

        subtotal_amount = 0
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
            subtotal_amount += subtotal

            bill_items.append({
                "product_id": product["product_id"],
                "quantity": quantity,
                "price": product["unit_price"]
            })

            discount_percent = float(session.get("discount_percent", 0))

            discount_amount = subtotal_amount * discount_percent / 100

            total_amount = round(subtotal_amount - discount_amount, 2)
        now = datetime.now()

        cursor = conn.execute(
    """INSERT INTO sales
    (sale_date, sale_time, user_id, total_amount,
     discount_percent, discount_amount)
    VALUES (?, ?, ?, ?, ?, ?)""",
    (
        now.strftime("%Y-%m-%d"),
        now.strftime("%H:%M:%S"),
        session["user_id"],
        total_amount,
        discount_percent,
        discount_amount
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
        session["discount_percent"] = 0
        session.modified = True

        flash(
           f"Bill generated successfully! "
           f"Bill ID: {sale_id} | "
           f"Subtotal: Rs. {subtotal_amount:.2f} | "
           f"Discount: {discount_amount:.2f} | "
           f"Final Amount: Rs. {total_amount:.2f}"
        )

    except (ValueError, TypeError) as error:
        conn.rollback()
        flash(str(error))

    except Exception:
        conn.rollback()
        flash("Something went wrong while generating the bill.")

    finally:
        conn.close()

    return redirect(url_for("view_bill", sale_id=sale_id))
@app.route("/bill/<int:sale_id>")
def view_bill(sale_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    sale = conn.execute(
        """
        SELECT sales.*, users.username
        FROM sales
        LEFT JOIN users ON sales.user_id = users.user_id
        WHERE sales.sale_id = ?
        """,
        (sale_id,)
    ).fetchone()

    bill_items = conn.execute(
        """
        SELECT products.name,
               sale_items.quantity,
               sale_items.price,
               (sale_items.quantity * sale_items.price) AS subtotal
        FROM sale_items
        JOIN products ON sale_items.product_id = products.product_id
        WHERE sale_items.sale_id = ?
        """,
        (sale_id,)
    ).fetchall()

    conn.close()

    if sale is None:
        flash("Bill not found!")
        return redirect(url_for("billing"))

    return render_template(
        "bill.html",
        sale=sale,
        bill_items=bill_items
    )
@app.route("/reports")
def reports():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session["role"] != "admin":
        return "Access Denied!"

    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")

    conn = get_db_connection()

    # DAILY SALES
    query = """
        SELECT sale_date, SUM(total_amount) AS revenue,
               COUNT(*) AS total_bills
        FROM sales
    """

    params = []

    if start_date and end_date:
        query += " WHERE sale_date BETWEEN ? AND ?"
        params = [start_date, end_date]
    elif start_date:
        query += " WHERE sale_date >= ?"
        params = [start_date]
    elif end_date:
        query += " WHERE sale_date <= ?"
        params = [end_date]

    query += " GROUP BY sale_date ORDER BY sale_date DESC"

    daily_sales = conn.execute(query, params).fetchall()

    # MONTHLY REVENUE
    monthly_query = """
        SELECT strftime('%Y-%m', sale_date) AS month,
               SUM(total_amount) AS revenue
        FROM sales
    """

    if start_date and end_date:
        monthly_query += " WHERE sale_date BETWEEN ? AND ?"
    elif start_date:
        monthly_query += " WHERE sale_date >= ?"
    elif end_date:
        monthly_query += " WHERE sale_date <= ?"

    monthly_query += " GROUP BY month ORDER BY month DESC"

    monthly_sales = conn.execute(
        monthly_query, params
    ).fetchall()

    # TOP SELLING PRODUCTS
    top_query = """
        SELECT products.name,
               SUM(sale_items.quantity) AS total_quantity,
               SUM(sale_items.quantity * sale_items.price) AS revenue
        FROM sale_items
        JOIN products
        ON sale_items.product_id = products.product_id
        JOIN sales
        ON sale_items.sale_id = sales.sale_id
    """

    if start_date and end_date:
        top_query += " WHERE sales.sale_date BETWEEN ? AND ?"
    elif start_date:
        top_query += " WHERE sales.sale_date >= ?"
    elif end_date:
        top_query += " WHERE sales.sale_date <= ?"

    top_query += """
        GROUP BY products.product_id
        ORDER BY total_quantity DESC
        LIMIT 10
    """

    top_products = conn.execute(
        top_query, params
    ).fetchall()

    # CATEGORY-WISE SALES
    category_query = """
        SELECT products.category,
               SUM(sale_items.quantity) AS total_quantity,
               SUM(sale_items.quantity * sale_items.price) AS revenue
        FROM sale_items
        JOIN products
        ON sale_items.product_id = products.product_id
        JOIN sales
        ON sale_items.sale_id = sales.sale_id
    """

    if start_date and end_date:
        category_query += " WHERE sales.sale_date BETWEEN ? AND ?"
    elif start_date:
        category_query += " WHERE sales.sale_date >= ?"
    elif end_date:
        category_query += " WHERE sales.sale_date <= ?"

    category_query += """
        GROUP BY products.category
        ORDER BY revenue DESC
    """

    category_sales = conn.execute(
        category_query, params
    ).fetchall()
     # SLOW MOVING PRODUCTS - DATE FILTER
    slow_query = """
        SELECT products.name,
               products.category,
               COALESCE(SUM(sale_items.quantity), 0) AS total_quantity
        FROM products
        LEFT JOIN sale_items
            ON products.product_id = sale_items.product_id
        LEFT JOIN sales
            ON sale_items.sale_id = sales.sale_id
    """

    slow_params = []

    if start_date and end_date:
        slow_query += " WHERE sales.sale_date BETWEEN ? AND ?"
        slow_params = [start_date, end_date]

    elif start_date:
        slow_query += " WHERE sales.sale_date >= ?"
        slow_params = [start_date]

    elif end_date:
        slow_query += " WHERE sales.sale_date <= ?"
        slow_params = [end_date]

    else:
        slow_query += """
            AND sales.sale_date >= date('now', '-30 days')
        """

    slow_query += """
        GROUP BY products.product_id
        HAVING total_quantity <= 5
        ORDER BY total_quantity ASC
    """

    slow_products = conn.execute(
        slow_query, slow_params
    ).fetchall()

    conn.close()
    return render_template(
        "reports.html",
        daily_sales=daily_sales,
        monthly_sales=monthly_sales,
        top_products=top_products,
        category_sales=category_sales,
        slow_products=slow_products,
        start_date=start_date,
        end_date=end_date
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



