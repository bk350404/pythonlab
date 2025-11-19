# =====================================================
# PROFESSIONAL BILLING SOFTWARE WITH MySQL DATABASE
# Full CRUD + GST 5% + PDF Invoice + Company Header
# =====================================================

import mysql.connector
from mysql.connector import Error
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
import os

# ==================== COMPANY DETAILS ====================
COMPANY_NAME = "STAR TRADERS"
COMPANY_ADDRESS = """123, MG Road, Near City Tower
Bangalore - 560001, Karnataka
GSTIN: 29ABCDE1234F1Z5 | Phone: +91 98765 43210"""
# ========================================================

# MySQL Configuration (Change if needed)
db_config = {
    'host': 'localhost',
    'user': 'root',        # Change to your MySQL username
    'password': '',        # Change to your MySQL password
    'database': 'billing_db'
}

def connect_db():
    try:
        conn = mysql.connector.connect(**db_config)
        if conn.is_connected():
            return conn
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        return None

def create_tables():
    conn = connect_db()
    if not conn:
        return
    cursor = conn.cursor()
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS customers (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        phone VARCHAR(15),
        address TEXT
    )''')
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS products (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(100) UNIQUE NOT NULL,
        price DECIMAL(10,2) NOT NULL
    )''')
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS invoices (
        invoice_no INT PRIMARY KEY,
        date DATETIME DEFAULT CURRENT_TIMESTAMP,
        customer_name VARCHAR(100),
        customer_phone VARCHAR(15),
        subtotal DECIMAL(10,2),
        gst DECIMAL(10,2),
        grand_total DECIMAL(10,2)
    )''')
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS invoice_items (
        id INT AUTO_INCREMENT PRIMARY KEY,
        invoice_no INT,
        product_name VARCHAR(100),
        qty INT,
        price DECIMAL(10,2),
        total DECIMAL(10,2),
        FOREIGN KEY (invoice_no) REFERENCES invoices(invoice_no)
    )''')
    
    conn.commit()
    cursor.close()
    conn.close()
    print("Database tables ready!")

create_tables()

# ================== CRUD OPERATIONS ==================
def add_customer():
    name = input("Customer Name: ")
    phone = input("Phone: ")
    address = input("Address (optional): ")
    
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO customers (name, phone, address) VALUES (%s, %s, %s)", (name, phone, address))
    conn.commit()
    cursor.close()
    conn.close()
    print("Customer added successfully!")

def view_customers():
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM customers")
    rows = cursor.fetchall()
    print("\n--- All Customers ---")
    for row in rows:
        print(f"ID: {row[0]} | {row[1]} | {row[2]} | {row[3]}")
    cursor.close()
    conn.close()

def add_product():
    name = input("Product Name: ")
    price = float(input("Price: "))
    
    conn = connect_db()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO products (name, price) VALUES (%s, %s)", (name, price))
        conn.commit()
        print("Product added!")
    except mysql.connector.IntegrityError:
        print("Product already exists!")
    cursor.close()
    conn.close()

def view_products():
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products")
    rows = cursor.fetchall()
    print("\nID   Product Name            Price")
    print("-" * 40)
    for row in rows:
        print(f"{str(row[0]).ljust(4)} {row[1].ljust(22)} ₹{row[2]}")
    cursor.close()
    conn.close()

def get_next_invoice_no():
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(invoice_no) FROM invoices")
    result = cursor.fetchone()[0]
    cursor.close()
    conn.close()
    return (result or 0) + 1

def generate_invoice():
    invoice_no = get_next_invoice_no()
    print(f"\n{'='*60}")
    print(f"INVOICE NO: {invoice_no} | {COMPANY_NAME}")
    print(f"{COMPANY_ADDRESS}")
    print(f"{'='*60}")
    
    customer_name = input("Customer Name: ") or "Walk-in"
    customer_phone = input("Phone (optional): ")
    
    items = []
    subtotal = 0
    
    view_products()
    
    while True:
        prod_name = input("\nEnter Product Name (or 0 to finish): ")
        if prod_name == "0":
            break
        
        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("SELECT price FROM products WHERE name = %s", (prod_name,))
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if not result:
            print("Product not found!")
            continue
        
        price = result[0]
        qty = int(input(f"Quantity for {prod_name}: "))
        total = price * qty
        subtotal += total
        
        items.append({
            "name": prod_name,
            "qty": qty,
            "price": price,
            "total": total
        })
        print(f"Added: {qty} x {prod_name} @ ₹{price} = ₹{total}")
    
    if not items:
        print("No items added!")
        return
    
    gst = round(subtotal * 0.05, 2)
    grand_total = round(subtotal + gst, 2)
    
    # Save to Database
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute('''
    INSERT INTO invoices (invoice_no, customer_name, customer_phone, subtotal, gst, grand_total)
    VALUES (%s, %s, %s, %s, %s, %s)
    ''', (invoice_no, customer_name, customer_phone, subtotal, gst, grand_total))
    
    for item in items:
        cursor.execute('''
        INSERT INTO invoice_items (invoice_no, product_name, qty, price, total)
        VALUES (%s, %s, %s, %s, %s)
        ''', (invoice_no, item['name'], item['qty'], item['price'], item['total']))
    
    conn.commit()
    cursor.close()
    conn.close()
    
    # Show & Generate PDF
    display_and_print_invoice(invoice_no, customer_name, customer_phone, items, subtotal, gst, grand_total)
    print(f"Invoice {invoice_no} saved to database!")

def display_and_print_invoice(invoice_no, customer_name, customer_phone, items, subtotal, gst, grand_total):
    print(f"\n{'='*60}")
    print(f"              FINAL INVOICE #{invoice_no}")
    print(f"{'='*60}")
    print(f"{COMPANY_NAME}")
    print(f"{COMPANY_ADDRESS}")
    print(f"Customer: {customer_name} | Phone: {customer_phone}")
    print(f"Date: {datetime.now().strftime('%d-%m-%Y %I:%M %p')}")
    print("-"*60)
    print(f"{'Item':<25} {'Qty':<6} {'Price':<10} {'Total'}")
    print("-"*60)
    for item in items:
        print(f"{item['name']:<25} {item['qty']:<6} ₹{item['price']:<9} ₹{item['total']}")
    print("-"*60)
    print(f"{'Subtotal':>48} ₹{subtotal:,.2f}")
    print(f"{'GST 5%':>48} ₹{gst:,.2f}")
    print(f"{'GRAND TOTAL':>48} ₹{grand_total:,.2f}")
    print(f"{'='*60}")
    print("Thank You! Visit Again!")
    
    generate_pdf(invoice_no, customer_name, customer_phone, items, subtotal, gst, grand_total)

def generate_pdf(invoice_no, customer_name, customer_phone, items, subtotal, gst, grand_total):
    filename = f"Invoice_{invoice_no}_{datetime.now().strftime('%Y%m%d')}.pdf"
    doc = SimpleDocTemplate(filename, pagesize=A4)
    elements = []
    styles = getSampleStyleSheet()
    
    elements.append(Paragraph(f"<b>{COMPANY_NAME}</b>", styles['Title']))
    elements.append(Paragraph(COMPANY_ADDRESS.replace('\n', '<br/>'), styles['Normal']))
    elements.append(Paragraph(f"Invoice #: <b>{invoice_no}</b> | Date: {datetime.now().strftime('%d %B %Y')}", styles['Normal']))
    elements.append(Paragraph(f"Customer: <b>{customer_name}</b> | Phone: {customer_phone}", styles['Normal']))
    elements.append(Spacer(1, 20))
    
    data = [["No.", "Item", "Qty", "Price", "Amount"]]
    for i, item in enumerate(items, 1):
        data.append([i, item['name'], item['qty'], f"₹{item['price']:.2f}", f"₹{item['total']:.2f}"])
    data += [["", "", "", "Subtotal", f"₹{subtotal:.2f}"],
             ["", "", "", "GST 5%", f"₹{gst:.2f}"],
             ["", "", "", "Total", f"₹{grand_total:.2f}"]]
    
    table = Table(data)
    table.setStyle(TableStyle([('GRID', (0,0), (-1,-1), 1, colors.black),
                               ('BACKGROUND', (0,0), (-1,0), colors.grey),
                               ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke)]))
    elements.append(table)
    elements.append(Spacer(1, 30))
    elements.append(Paragraph("Thank You!", styles['Normal']))
    
    doc.build(elements)
    print(f"PDF Saved: {filename}")
    try:
        os.startfile(filename, "print")
    except:
        pass

def view_invoices():
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT invoice_no, date, customer_name, grand_total FROM invoices ORDER BY date DESC")
    rows = cursor.fetchall()
    print("\nRecent Invoices:")
    for row in rows:
        print(f"#{row[0]} | {row[1]} | {row[2]} | ₹{row[3]}")
    cursor.close()
    conn.close()

# ================= MAIN MENU =================
if __name__ == "__main__":
    print(f"\n{COMPANY_NAME} - Billing System with MySQL".center(60))
    print("="*60)
    
    while True:
        print("\n1. Add Customer")
        print("2. View Customers")
        print("3. Add Product")
        print("4. View Products")
        print("5. Create New Invoice")
        print("6. View Invoices")
        print("7. Exit")
        
        choice = input("\nChoose option: ")
        
        if choice == "1": add_customer()
        elif choice == "2": view_customers()
        elif choice == "3": add_product()
        elif choice == "4": view_products()
        elif choice == "5": generate_invoice()
        elif choice == "6": view_invoices()
        elif choice == "7": 
            print("Thank You!")
            break
        else:
            print("Invalid choice!")