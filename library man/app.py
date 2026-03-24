import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, session, url_for, flash, abort
from flask_wtf.csrf import CSRFProtect
from dotenv import load_dotenv

# Import custom modules
from password_utils import hash_password, verify_password
from auth import login_required
from security_headers import add_security_headers

load_dotenv()

app = Flask(__name__)
app.config.from_object("config.Config")
csrf = CSRFProtect(app)
app.after_request(add_security_headers)

def get_db():
    conn = sqlite3.connect("library.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    # Table 1: Books (Unified to 'quantity')
    conn.execute('''CREATE TABLE IF NOT EXISTS books 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  title TEXT NOT NULL, 
                  author TEXT NOT NULL, 
                  quantity INTEGER NOT NULL)''')
    
    # Table 2: Issued Records
    conn.execute('''CREATE TABLE IF NOT EXISTS issued 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  book_id INTEGER, 
                  book_title TEXT, 
                  student_name TEXT, 
                  issue_date TEXT, 
                  return_date TEXT,
                  FOREIGN KEY(book_id) REFERENCES books(id))''')
    
    # Table 3: Users (Admin)
    conn.execute('''CREATE TABLE IF NOT EXISTS users 
                 (user_id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  username TEXT UNIQUE, 
                  password TEXT)''')
    
    # Check if admin exists
    admin = conn.execute("SELECT * FROM users WHERE username = 'admin'").fetchone()
    if not admin:
        conn.execute("INSERT INTO users (username, password) VALUES (?, ?)", 
                     ("admin", hash_password("1234")))
    conn.commit()
    conn.close()

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        conn.close()

        if user and verify_password(user["password"], password):
            session["user"] = username
            return redirect(url_for("index"))
        else:
            return render_template("login.html", error="Invalid Credentials")
    return render_template("login.html")

@app.route("/")
@login_required
def index():
    search = request.args.get("search")
    conn = get_db()
    if search:
        books = conn.execute("SELECT * FROM books WHERE title LIKE ? OR author LIKE ?", 
                             (f"%{search}%", f"%{search}%")).fetchall()
    else:
        books = conn.execute("SELECT * FROM books").fetchall()
    conn.close()
    return render_template("index.html", books=books)

@app.route("/add", methods=["GET", "POST"])
@login_required
def add_book():
    if request.method == "POST":
        title = request.form.get("title")
        author = request.form.get("author")
        quantity = int(request.form.get("quantity", 0))

        conn = get_db()
        existing = conn.execute("SELECT * FROM books WHERE title=? AND author=?", (title, author)).fetchone()

        if existing and not request.form.get("confirm_add"):
            conn.close()
            return render_template("add_book.html", exists=True, title=title, author=author, quantity=quantity)
        
        if existing:
            conn.execute("UPDATE books SET quantity = quantity + ? WHERE id = ?", (quantity, existing["id"]))
        else:
            conn.execute("INSERT INTO books (title, author, quantity) VALUES (?, ?, ?)", (title, author, quantity))
        
        conn.commit()
        conn.close()
        return redirect(url_for("index"))
    return render_template("add_book.html")

@app.route("/issue/<int:book_id>", methods=["GET", "POST"])
@login_required
def issue_book(book_id):
    conn = get_db()
    book = conn.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()

    if not book:
        conn.close()
        abort(404)

    if request.method == "POST":
        student_name = request.form.get("student_name")
        if book["quantity"] > 0:
            conn.execute("INSERT INTO issued (book_id, book_title, student_name, issue_date) VALUES (?, ?, ?, ?)",
                         (book_id, book["title"], student_name, datetime.now().strftime("%Y-%m-%d")))
            conn.execute("UPDATE books SET quantity = quantity - 1 WHERE id=?", (book_id,))
            conn.commit()
        conn.close()
        return redirect(url_for("issued_books"))

    conn.close()
    return render_template("issue_book.html", book=book)

@app.route("/issued")
@login_required
def issued_books():
    search = request.args.get("search")
    conn = get_db()
    if search:
        records = conn.execute("SELECT * FROM issued WHERE student_name LIKE ?", (f"%{search}%",)).fetchall()
    else:
        records = conn.execute("SELECT * FROM issued").fetchall()
    conn.close()
    return render_template("issued_books.html", records=records)

@app.route("/return/<int:issue_id>")
@login_required
def return_book(issue_id):
    conn = get_db()
    issue = conn.execute("SELECT * FROM issued WHERE id=?", (issue_id,)).fetchone()
    if issue and not issue["return_date"]:
        conn.execute("UPDATE books SET quantity = quantity + 1 WHERE id=?", (issue["book_id"],))
        conn.execute("UPDATE issued SET return_date=? WHERE id=?", (datetime.now().strftime("%Y-%m-%d"), issue_id))
        conn.commit()
    conn.close()
    return redirect(url_for("issued_books"))

@app.route("/delete/<int:book_id>")
@login_required
def delete_book(book_id):
    conn = get_db()
    issued = conn.execute("SELECT * FROM issued WHERE book_id=? AND return_date IS NULL", (book_id,)).fetchone()
    if issued:
        conn.close()
        return "Cannot delete. Book is currently issued!", 400
    conn.execute("DELETE FROM books WHERE id=?", (book_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("index"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)