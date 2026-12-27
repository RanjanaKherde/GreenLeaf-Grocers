# 🌱 GreenLeaf Grocers – Inventory & Sales Management System

## 📌 Project Overview

GreenLeaf Grocers is a web-based Inventory and Sales Management System developed using Python Flask and SQLite.

The system helps grocery store administrators and cashiers manage products, suppliers, inventory, billing, discounts and sales reports efficiently.

## 🚀 Features

- Admin and Cashier Login
- Role-Based Access Control
- Product Management (Add, View, Edit, Delete)
- Supplier Management
- Inventory and Stock Management
- Sales Billing System
- Multiple Products in a Single Bill
- Discount Calculation (0%–50%)
- Automatic Stock Deduction
- Printable Customer Bills
- Daily Sales Reports
- Monthly Revenue Reports
- Top Selling Products Analysis
- Category-wise Sales Reports
- Slow-Moving Products Reports
- Date Range Filter
- CSV Product Import
- CSV Sales Report Export
- Dashboard with Charts and Analytics
- Low Stock and Expiry Alerts

## 🛠️ Technologies Used

- Python
- Flask
- SQLite
- HTML
- CSS
- JavaScript
- Bootstrap (if used)
- Chart.js
- Jinja2
- Pytest

## 📂 Project Structure

```text
GreenLeaf_Grocers/
│
├── app.py
├── database.py
├── seed_data.py
├── greenleaf.db
├── requirements.txt
├── sample_products.csv
│
├── templates/
│   ├── login.html
│   ├── dashboard.html
│   ├── products.html
│   ├── billing.html
│   ├── bill.html
│   ├── reports.html
│   ├── suppliers.html
│   └── edit_supplier.html
│
├── static/
│   └── css/
│       └── style.css
│
└── tests/
    └── test_app.py
```

## ⚙️ Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/RanjanaKherde/GreenLeaf-Grocers.git
```

### 2. Open Project Folder

```bash
cd GreenLeaf-Grocers
```

### 3. Create Virtual Environment

```bash
python -m venv .venv
```

### 4. Activate Virtual Environment

Windows PowerShell:

```bash
.venv\Scripts\Activate
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the Application

```bash
python app.py
```

### 7. Open in Browser

```text
http://127.0.0.1:5000
```

## 🔐 Demo Login Credentials

**Admin Login**

- Username: `admin`
- Password: `admin123`

**Cashier Login**

- Username: `cashier`
- Password: `cashier123`

*Note: These are development/demo credentials. Change them before production deployment.*

## 🧪 Testing

Run automated tests using:

```bash
python -m pytest tests/test_app.py -v
```

**Latest Test Results:**
- Total Tests: 12
- Passed: 12
- Failed: 0

## 👩‍💻 Developer

**Project Name:** GreenLeaf Grocers – Inventory & Sales Management System

**Organization:** Unified Mentor Pvt. Ltd.

**Project Type:** Internship Project

## 🔗 GitHub Repository

https://github.com/RanjanaKherde/GreenLeaf-Grocers

---

**GreenLeaf Grocers – Making Grocery Management Smarter! 🌱**

## Live Demo
Live Application:
https://greenleaf-grocers-sx60.onrender.com