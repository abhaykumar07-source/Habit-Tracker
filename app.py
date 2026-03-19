from flask import Flask, render_template, request, redirect, session, url_for, flash
import sqlite3
from functools import wraps
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = "habit_tracker_final_2026"

def get_db():
    conn = sqlite3.connect("habits.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT)")
    conn.execute("""
    CREATE TABLE IF NOT EXISTS habits (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        user_id INTEGER, 
        name TEXT, 
        status INTEGER DEFAULT 0, 
        streak INTEGER DEFAULT 0, 
        last_completed TEXT, 
        created_at TEXT
    )""")
    conn.commit()
    conn.close()

init_db()

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session: return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

@app.route("/")
def index():
    return redirect(url_for("dashboard")) if "user_id" in session else redirect(url_for("login"))

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        u = request.form.get("username").strip()
        p = request.form.get("password").strip()
        
        if not u or not p:
            flash("Please fill in all details!", "error")
            return redirect(url_for("signup"))

        conn = get_db()
        try:
            cur = conn.cursor()
            cur.execute("INSERT INTO users (username, password) VALUES (?, ?)", (u, p))
            user_id = cur.lastrowid
            
            # Default Habits
            defaults = ["Drink Water 💧", "Exercise 🏃", "Study 📚"]
            today = datetime.now().strftime("%Y-%m-%d")
            for h in defaults:
                cur.execute("INSERT INTO habits (user_id, name, created_at, status, streak) VALUES (?, ?, ?, 0, 0)", 
                            (user_id, h, today))
            
            conn.commit()
            flash("Account created! Please login.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username already exists!", "error")
            return redirect(url_for("signup"))
        except Exception as e:
            flash("Registration failed. Try again.", "error")
            return redirect(url_for("signup"))
        finally:
            conn.close()
    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = request.form.get("username").strip()
        p = request.form.get("password").strip()
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username=? AND password=?", (u, p)).fetchone()
        conn.close()
        if user:
            session["user_id"], session["username"] = user["id"], user["username"]
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid username or password!", "error")
            return redirect(url_for("login"))
    return render_template("login.html")

@app.route("/dashboard")
@login_required
def dashboard():
    today_str = datetime.now().strftime("%d %b, %Y")
    conn = get_db()
    habits = conn.execute("SELECT * FROM habits WHERE user_id=?", (session["user_id"],)).fetchall()
    
    total = len(habits)
    done = len([h for h in habits if h["status"] == 1])
    progress = int((done / total) * 100) if total > 0 else 0
    conn.close()
    return render_template("dashboard.html", habits=habits, progress=progress, username=session["username"], date=today_str)

@app.route("/add", methods=["POST"])
@login_required
def add():
    name = request.form.get("habit").strip()
    if name:
        conn = get_db()
        conn.execute("INSERT INTO habits (user_id, name, created_at) VALUES (?, ?, ?)", 
                     (session["user_id"], name, datetime.now().strftime("%Y-%m-%d")))
        conn.commit()
        conn.close()
    return redirect(url_for("dashboard"))

@app.route("/toggle/<int:id>")
@login_required
def toggle(id):
    conn = get_db()
    habit = conn.execute("SELECT * FROM habits WHERE id=? AND user_id=?", (id, session["user_id"])).fetchone()
    if habit:
        new_status = 1 if habit["status"] == 0 else 0
        streak = habit["streak"]
        today = datetime.now().date()
        if new_status == 1:
            last = habit["last_completed"]
            if last:
                ldate = datetime.strptime(last, "%Y-%m-%d").date()
                if today == ldate + timedelta(days=1): streak += 1
                elif today > ldate + timedelta(days=1): streak = 1
            else: streak = 1
            conn.execute("UPDATE habits SET status=?, streak=?, last_completed=? WHERE id=?", 
                         (1, streak, today.strftime("%Y-%m-%d"), id))
        else:
            conn.execute("UPDATE habits SET status=0 WHERE id=?", (id,))
        conn.commit()
    conn.close()
    return redirect(url_for("dashboard"))

@app.route("/delete/<int:id>")
@login_required
def delete(id):
    conn = get_db()
    conn.execute("DELETE FROM habits WHERE id=? AND user_id=?", (id, session["user_id"]))
    conn.commit()
    conn.close()
    return redirect(url_for("dashboard"))

@app.route("/reports")
@login_required
def reports():
    conn = get_db()
    habits = conn.execute("SELECT * FROM habits WHERE user_id=?", (session["user_id"],)).fetchall()
    conn.close()
    streaks = [h["streak"] for h in habits] if habits else [0]
    total = len(habits)
    completed = len([h for h in habits if h["status"] == 1])
    best = max(streaks) if streaks else 0
    return render_template("reports.html", total=total, completed=completed, best_streak=best)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("logout_page"))

@app.route("/logout_page")
def logout_page():
    return render_template("login.html")

if __name__ == "__main__":
    app.run(debug=True)