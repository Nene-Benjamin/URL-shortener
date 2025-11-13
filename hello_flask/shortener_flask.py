from flask import Flask
app = Flask(__name__)
@app.route("/")
def home():
    return "Hello, Flask!"
# shortener_flask.py
"""
Tiny URL shortener with Flask + SQLite.
Install: pip install flask
Run: python shortener_flask.py
"""

from flask import Flask, request, redirect, jsonify, abort
import sqlite3
import threading
import string

DB = "urls.db"
BASE = string.digits + string.ascii_letters  # base62 charset
BASE_LEN = len(BASE)

app = Flask(__name__)
lock = threading.Lock()  # protect sqlite writes in multithreaded server

def init_db():
    with sqlite3.connect(DB) as conn:
        c = conn.cursor()
        c.execute("""
        CREATE TABLE IF NOT EXISTS urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            visits INTEGER DEFAULT 0
        )
        """)
        conn.commit()

def encode(n: int) -> str:
    if n == 0: return BASE[0]
    s = []
    while n:
        n, r = divmod(n, BASE_LEN)
        s.append(BASE[r])
    return ''.join(reversed(s))

def decode(code: str) -> int:
    n = 0
    for ch in code:
        n = n * BASE_LEN + BASE.index(ch)
    return n

from flask import Flask, request, redirect, jsonify, abort, render_template
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/shorten", methods=["POST"])
def shorten():
    data = request.get_json() or request.form
    url = data.get("url") if isinstance(data, dict) else None
    if not url:
        return jsonify({"error": "send url via JSON {\"url\": \"https://...\"} or form"}), 400

    with lock, sqlite3.connect(DB) as conn:
        c = conn.cursor()
        c.execute("INSERT INTO urls (original) VALUES (?)", (url,))
        last_id = c.lastrowid
        conn.commit()
    code = encode(last_id)
    short = request.host_url.rstrip("/") + "/" + code
    return jsonify({"short_code": code, "short_url": short, "original": url})

@app.route("/<code>")
def redirect_code(code):
    try:
        id_ = decode(code)
    except ValueError:
        abort(404)
    with lock, sqlite3.connect(DB) as conn:
        c = conn.cursor()
        c.execute("SELECT original FROM urls WHERE id = ?", (id_,))
        row = c.fetchone()
        if not row:
            abort(404)
        original = row[0]
        c.execute("UPDATE urls SET visits = visits + 1 WHERE id = ?", (id_,))
        conn.commit()
    return redirect(original, code=302)

@app.route("/info/<code>")
def info(code):
    try:
        id_ = decode(code)
    except ValueError:
        return jsonify({"error": "invalid code"}), 404
    with sqlite3.connect(DB) as conn:
        c = conn.cursor()
        c.execute("SELECT id, original, created_at, visits FROM urls WHERE id = ?", (id_,))
        row = c.fetchone()
        if not row:
            return jsonify({"error": "not found"}), 404
        id_, original, created_at, visits = row
        return jsonify({"code": code, "id": id_, "original": original, "created_at": created_at, "visits": visits})

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)

