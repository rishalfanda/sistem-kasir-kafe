"""Kopiku — POS satu komputer, hanya memakai pustaka standar Python."""
import argparse
from contextlib import closing
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit, parse_qs
from uuid import UUID

ROOT = Path(__file__).resolve().parent
FILES = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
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
    return db


def initialize(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as db, db:
        db.executescript("""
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
        db.execute("BEGIN IMMEDIATE")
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


def checkout(db, data):
    key = label(data.get("requestId"), 36)
    require(str(UUID(key)) == key)
    request = json.dumps(data, sort_keys=True)
    db.execute("BEGIN IMMEDIATE")
    existing = db.execute("SELECT * FROM sales WHERE request_id=?", (key,)).fetchone()
    if existing:
        require(existing["request"] == request, "Transaksi sudah tersimpan. Cek riwayat.")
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
                   service=service, table=table)
    created = datetime.now().isoformat(timespec="seconds")
    cursor = db.execute("INSERT INTO sales(created,request_id,request,receipt) VALUES(?,?,?,?)",
                        (created, key, request, json.dumps(receipt)))
    return dict(receipt, id=cursor.lastrowid, created=created)


class Handler(BaseHTTPRequestHandler):
    def send_content(self, status, content, mime="application/json"):
        if mime == "application/json":
            content = json.dumps(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime if mime == "image/png" else mime+"; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "private, max-age=3600" if mime == "image/png" else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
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
            post and self.headers.get("Origin", f"http://{host}") != f"http://{host}"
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
                if url.path == "/api/menu":
                    result = save_product(db, data) if post else [
                        dict(row) for row in db.execute("SELECT * FROM products ORDER BY id")]
                elif url.path == "/api/sales" and post:
                    result = checkout(db, data)
                elif url.path == "/api/sales":
                    day = date.fromisoformat(parse_qs(url.query).get("date", [date.today().isoformat()])[0])
                    rows = db.execute("SELECT id,created,receipt FROM sales WHERE created>=? AND created<? "
                                      "ORDER BY id DESC", (day.isoformat(), day.isoformat()+"Z"))
                    result = [read_receipt(row) for row in rows]
                else:
                    return self.send_content(404, {"error": "Tidak ditemukan."})
            self.send_content(200, result)
        except (json.JSONDecodeError, UnicodeError, RecursionError, TypeError):
            self.send_content(400, {"error": "Format data salah."})
        except ValueError as error:
            self.send_content(400, {"error": str(error)})
        except sqlite3.IntegrityError:
            self.send_content(409, {"error": "Nama menu sudah digunakan."})
        except sqlite3.Error:
            self.send_content(503, {"error": "Database belum bisa diakses. Coba lagi."})


def serve(port, path):
    initialize(path)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.db_path = path
    return httpd


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "kopiku.sqlite3")
    args = parser.parse_args()
    with serve(args.port, args.db) as server:
        print(f"Kopiku siap di http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
