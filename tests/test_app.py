
import pytest
import database
import app as flask_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Separate test database
    test_db = tmp_path / "test_greenleaf.db"
    monkeypatch.setattr(database, "DATABASE", test_db)

    database.init_db()
    flask_app.create_default_users()

    flask_app.app.config["TESTING"] = True

    with flask_app.app.test_client() as client:
        yield client


def login(client, username="admin", password="admin123"):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=True
    )


def add_test_product():
    conn = database.get_db_connection()
    cursor = conn.execute("""
        INSERT INTO products
        (name, category, unit_price, stock_qty, reorder_level)
        VALUES (?, ?, ?, ?, ?)
    """, ("Test Rice", "Grocery", 50, 20, 5))
    product_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return product_id


# Test 1: Admin login
def test_admin_login(client):
    response = login(client)
    assert response.status_code == 200
    assert b"Dashboard" in response.data


# Test 2: Invalid login
def test_invalid_login(client):
    response = client.post(
        "/login",
        data={"username": "admin", "password": "wrong"}
    )
    assert b"Invalid username or password" in response.data


# Test 3: Dashboard requires login
def test_dashboard_requires_login(client):
    response = client.get("/dashboard")
    assert response.status_code == 302
    assert "/login" in response.location


# Test 4: Admin can access products
def test_admin_products_access(client):
    login(client)
    response = client.get("/products")
    assert response.status_code == 200


# Test 5: Cashier cannot access products
def test_cashier_products_denied(client):
    login(client, "cashier", "cashier123")
    response = client.get("/products")
    assert response.status_code == 200
    assert b"Access Denied" in response.data


# Test 6: Admin can add product
def test_add_product(client):
    login(client)

    response = client.post("/products/add", data={
        "name": "Sugar",
        "category": "Grocery",
        "unit_price": "45",
        "stock_qty": "30",
        "reorder_level": "5"
    })

    assert response.status_code == 302

    conn = database.get_db_connection()
    product = conn.execute(
        "SELECT * FROM products WHERE name = 'Sugar'"
    ).fetchone()
    conn.close()

    assert product is not None
    assert product["stock_qty"] == 30


# Test 7: Admin can edit product
def test_edit_product(client):
    login(client)
    product_id = add_test_product()

    response = client.post(
        f"/products/edit/{product_id}",
        data={
            "name": "Updated Rice",
            "category": "Grocery",
            "unit_price": "60",
            "stock_qty": "25",
            "reorder_level": "5"
        }
    )

    assert response.status_code == 302

    conn = database.get_db_connection()
    product = conn.execute(
        "SELECT * FROM products WHERE product_id = ?",
        (product_id,)
    ).fetchone()
    conn.close()

    assert product["name"] == "Updated Rice"
    assert product["unit_price"] == 60


# Test 8: Admin can delete product
def test_delete_product(client):
    login(client)
    product_id = add_test_product()

    response = client.post(f"/products/delete/{product_id}")
    assert response.status_code == 302

    conn = database.get_db_connection()
    product = conn.execute(
        "SELECT * FROM products WHERE product_id = ?",
        (product_id,)
    ).fetchone()
    conn.close()

    assert product is None


# Test 9: Cashier can access billing
def test_cashier_billing_access(client):
    login(client, "cashier", "cashier123")
    response = client.get("/billing")
    assert response.status_code == 200


# Test 10: Bill generation reduces stock
def test_generate_bill_reduces_stock(client):
    login(client, "cashier", "cashier123")
    product_id = add_test_product()

    with client.session_transaction() as session:
        session["cart"] = {str(product_id): 2}

    response = client.post("/generate_bill")
    assert response.status_code == 302

    conn = database.get_db_connection()

    product = conn.execute(
        "SELECT stock_qty FROM products WHERE product_id = ?",
        (product_id,)
    ).fetchone()

    sale = conn.execute(
        "SELECT * FROM sales"
    ).fetchone()

    conn.close()

    assert product["stock_qty"] == 18
    assert sale is not None
    assert sale["total_amount"] == 100


# Test 11: Admin can access reports
def test_admin_reports_access(client):
    login(client)
    response = client.get("/reports")
    assert response.status_code == 200


# Test 12: Admin can export CSV
def test_csv_export(client):
    login(client)
    response = client.get("/export_reports")

    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    assert b"Date,Time,Product" in response.data
