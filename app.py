"""Kopiku — POS satu komputer, hanya memakai pustaka standar Python."""
import argparse
from contextlib import closing
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sqlite3
import time
from urllib.parse import urlsplit, parse_qs
from uuid import UUID

import auth

ROOT = Path(__file__).resolve().parent
FILES = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
         "/account.js": ("account.js", "text/javascript"),
         "/app.js": ("app.js", "text/javascript"), "/menu.png": ("menu.png", "image/png")}
SEED = [
    ("Es Kopi Susu", "Kopi", 22000), ("Cappuccino", "Kopi", 25000),
    ("Matcha Latte", "Non-Kopi", 28000), ("Butter Croissant", "Pastri", 20000),
    ("Es Americano", "Kopi", 18000), ("Chicken Sandwich", "Makanan", 32000),
    ("Lemon Tea", "Non-Kopi", 16000), ("Basque Cheesecake", "Pastri", 30000),
    ("Caffè Latte", "Kopi", 24000), ("Kentang Goreng", "Makanan", 20000),
    ("Es Cokelat", "Non-Kopi", 25000), ("Nasi Goreng", "Makanan", 30000),
    ("Espresso", "Kopi", 15000), ("Choco Chip Cookies", "Pastri", 15000),
    ("Strawberry Milk", "Non-Kopi", 26000), ("Spaghetti Aglio Olio", "Makanan", 35000)
]


def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def initialize(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as db, db:
        columns = {row["name"] for row in db.execute("PRAGMA table_info(sales)")}
        if columns and not {"cashier_id", "session_id"} <= columns:
            backup = path.with_name(f"{path.name}.pre-auth-{secrets.token_hex(6)}.bak")
            with closing(sqlite3.connect(backup)) as copy:
                db.backup(copy)
                if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Cadangan tidak valid. Migrasi dibatalkan.")
        db.executescript("""
            BEGIN IMMEDIATE;
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                category TEXT NOT NULL, price INTEGER NOT NULL CHECK(price>0),
                photo INTEGER, available INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY, created TEXT NOT NULL,
                request_id TEXT UNIQUE NOT NULL, request TEXT NOT NULL, receipt TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS sales_date ON sales(created);
        """)
        auth.migrate(db)
        if not db.execute("SELECT 1 FROM products LIMIT 1").fetchone():
            db.executemany("INSERT INTO products(name,category,price,photo) VALUES(?,?,?,?)",
                           [(*row, i) for i, row in enumerate(SEED)])


def require(condition, message="Data tidak valid."):
    if not condition:
        raise ValueError(message)


def number(value, low, high):
    require(type(value) is int and low <= value <= high, "Angka di luar batas.")
    return value


def label(value, limit):
    require(isinstance(value, str) and len(value) <= limit and (not value or value.isprintable()))
    return value.strip()


def save_product(db, data):
    name = label(data.get("name"), 60)
    category = data.get("category")
    require(name and category in {row[1] for row in SEED}, "Cek nama dan kategori menu.")
    price = number(data.get("price"), 1, 100_000_000)
    photo = data.get("photo")
    if photo is not None:
        number(photo, 0, len(SEED) - 1)
    require(type(data.get("available")) is bool)
    values = (name, category, price, photo, data["available"])
    if "id" in data:
        key = number(data["id"], 1, 2**31)
        result = db.execute("UPDATE products SET name=?,category=?,price=?,photo=?,available=? WHERE id=?",
                            (*values, key))
        require(result.rowcount == 1, "Menu tidak ditemukan.")
    else:
        db.execute("INSERT INTO products(name,category,price,photo,available) VALUES(?,?,?,?,?)", values)
    return {"ok": True}


def read_receipt(row):
    return dict(json.loads(row["receipt"]), id=row["id"], created=row["created"])


def checkout(db, data, user):
    key = label(data.get("requestId"), 36)
    require(str(UUID(key)) == key)
    request = json.dumps(data, sort_keys=True)
    if not db.in_transaction:
        db.execute("BEGIN IMMEDIATE")
    existing = db.execute("SELECT * FROM sales WHERE request_id=?", (key,)).fetchone()
    if existing:
        require(existing["cashier_id"] == user["id"] and existing["session_id"] == user["session_id"]
                and existing["request"] == request, "Transaksi sudah tersimpan. Cek riwayat.")
        return read_receipt(existing)

    items = data.get("items")
    require(isinstance(items, list) and 1 <= len(items) <= 100, "Pesanan harus berisi 1–100 jenis menu.")
    lines, seen = [], set()
    subtotal = 0
    for item in items:
        require(isinstance(item, dict))
        pid = number(item.get("id"), 1, 2**31)
        qty = number(item.get("qty"), 1, 99)
        require(pid not in seen)
        seen.add(pid)
        product = db.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        require(product and product["available"] and product["price"] == item.get("price")
                and product["name"] == item.get("name"), "Menu berubah. Muat ulang dan periksa pesanan.")
        subtotal += qty * product["price"]
        lines.append(dict(id=pid, name=product["name"], price=product["price"], qty=qty))

    percent = number(data.get("percent"), 0, 100)
    if percent > auth.DISCOUNT_LIMIT[user["role"]]:
        raise auth.Denied(403, "Diskon kasir maksimal 10%.")
    discount = subtotal * percent // 100
    total = subtotal - discount
    require(data.get("total") == total, "Total berubah. Periksa pesanan.")
    method = data.get("method")
    require(method in ("Tunai", "QRIS", "Kartu"))
    if method == "Tunai":
        paid = number(data.get("paid"), 0, 10**12)
        require(paid >= total, "Uang tunai kurang.")
    else:
        require(data.get("confirmed") is True and data.get("paid") == total,
                "Konfirmasi pembayaran terlebih dahulu.")
        paid = total
    customer = label(data.get("customer", ""), 50)
    service = data.get("service")
    require(service in ("Makan di sini", "Bawa pulang"))
    table = label(data.get("table", ""), 12) if service == "Makan di sini" else ""
    receipt = dict(items=lines, subtotal=subtotal, percent=percent, discount=discount, total=total,
                   method=method, paid=paid, change=paid-total, customer=customer,
                   service=service, table=table, cashier=user["username"])
    created = datetime.now().isoformat(timespec="seconds")
    cursor = db.execute("""INSERT INTO sales(created,request_id,request,receipt,cashier_id,session_id)
                           VALUES(?,?,?,?,?,?)""",
                        (created, key, request, json.dumps(receipt), user["id"], user["session_id"]))
    return dict(receipt, id=cursor.lastrowid, created=created)


def list_sales(db, user, query):
    day = date.fromisoformat(parse_qs(query).get("date", [date.today().isoformat()])[0])
    sql = "SELECT id,created,receipt FROM sales WHERE created>=? AND created<?"
    params = [day.isoformat(), day.isoformat()+"Z"]
    if user["role"] == "cashier":
        sql += " AND cashier_id=? AND session_id=?"
        params.extend([user["id"], user["session_id"]])
    return [read_receipt(row) for row in db.execute(sql+" ORDER BY id DESC", params)]


class Handler(BaseHTTPRequestHandler):
    def send_content(self, status, content, mime="application/json"):
        if mime == "application/json":
            content = json.dumps(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime if mime == "image/png" else mime+"; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "private, max-age=3600" if mime == "image/png" else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if status == 200 and hasattr(self, "session_cookie"):
            self.send_header("Set-Cookie", self.session_cookie)
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        self.handle_request(False)

    def do_POST(self):
        self.handle_request(True)

    def handle_request(self, post):
        host = self.headers.get("Host")
        port = self.server.server_port
        if host not in (f"localhost:{port}", f"127.0.0.1:{port}") or (
            post and self.headers.get("Origin") != f"http://{host}"
        ):
            return self.send_content(403, {"error": "Akses ditolak."})
        try:
            url = urlsplit(self.path)
            if not post and url.path in FILES:
                name, mime = FILES[url.path]
                return self.send_content(200, (ROOT / "static" / name).read_bytes(), mime)
            with closing(connect(self.server.db_path)) as db, db:
                if post:
                    require(self.headers.get_content_type() == "application/json")
                    size = int(self.headers.get("Content-Length", "0"))
                    require(0 < size <= 65536)
                    data = json.loads(self.rfile.read(size))
                    require(isinstance(data, dict))
                db.execute("BEGIN" if not post and url.path == "/api/session" else "BEGIN IMMEDIATE")
                result = self.route(db, url, data if post else None)
            self.send_content(200, result)
        except auth.Denied as error:
            self.send_content(error.status, {"error": str(error)})
        except (json.JSONDecodeError, UnicodeError, RecursionError, TypeError):
            self.send_content(400, {"error": "Format data salah."})
        except ValueError as error:
            self.send_content(400, {"error": str(error)})
        except sqlite3.IntegrityError:
            self.send_content(409, {"error": "Nama menu sudah digunakan."})
        except sqlite3.Error:
            self.send_content(503, {"error": "Database belum bisa diakses. Coba lagi."})

    def route(self, db, url, data):
        path = url.path
        post = data is not None
        port = self.server.server_port
        user = auth.session(db, self.headers, port)
        if path == "/api/session" and not post:
            return auth.public_session(user) if user else {"user": None, "setup": auth.needs_owner(db)}
        if post and path in ("/api/setup", "/api/login"):
            if user:
                raise auth.Denied(409, "Akun sudah masuk. Muat ulang halaman.")
            code = self.server.setup_code if path == "/api/setup" else None
            token = auth.sign_in(db, data, code)
            self.session_cookie = auth.cookie(port, token)
            return {"ok": True}

        owner_only = path in ("/api/users", "/api/report") or (path == "/api/menu" and post)
        auth.authorize(user, self.headers, owner_only)
        db.execute("UPDATE sessions SET last_seen=? WHERE id=?", (int(time.time()), user["session_id"]))
        if path == "/api/logout" and post:
            db.execute("DELETE FROM sessions WHERE id=?", (user["session_id"],))
            self.session_cookie = auth.cookie(port, "")
            return {"ok": True}
        if path == "/api/password" and post:
            auth.update_own_password(db, user, data)
            self.session_cookie = auth.cookie(port, "")
            return {"ok": True}
        if path == "/api/users":
            if post:
                auth.manage_cashier(db, data)
            return [dict(row) for row in db.execute(
                "SELECT id,username,active FROM users WHERE role='cashier' ORDER BY username")]
        if path == "/api/menu":
            return save_product(db, data) if post else [
                dict(row) for row in db.execute("SELECT * FROM products ORDER BY id")]
        if path == "/api/sales" and post:
            return checkout(db, data, user)
        if not post and path in ("/api/sales", "/api/report"):
            return list_sales(db, user, url.query)
        raise auth.Denied(404, "Tidak ditemukan.")


def serve(port, path):
    initialize(path)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.db_path = path
    with closing(connect(path)) as db:
        httpd.setup_code = secrets.token_hex(6) if auth.needs_owner(db) else ""
    return httpd


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "kopiku.sqlite3")
    args = parser.parse_args()
    with serve(args.port, args.db) as server:
        if server.setup_code:
            print("Kode awal pemilik (rahasia):", server.setup_code, flush=True)
        print(f"Kopiku siap di http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
