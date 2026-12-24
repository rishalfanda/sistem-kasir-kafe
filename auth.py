"""Akun lokal, sesi per login, dan otorisasi Kopiku."""
import hashlib
from http.cookies import SimpleCookie, CookieError
import re
import secrets
import sqlite3
import time

IDLE_SECONDS = 30 * 60
MAX_SECONDS = 12 * 3600
DISCOUNT_LIMIT = {"owner": 100, "cashier": 10}
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS users (
       id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
       password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('owner','cashier')),
       active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)))""",
    """CREATE TABLE IF NOT EXISTS sessions (
       id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id),
       token_hash TEXT NOT NULL UNIQUE, csrf TEXT NOT NULL, created INTEGER NOT NULL,
       last_seen INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS login_failures (
       name TEXT NOT NULL, attempted INTEGER NOT NULL)""",
)


class Denied(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def migrate(db):
    for sql in SCHEMA:
        db.execute(sql)
    columns = {row["name"] for row in db.execute("PRAGMA table_info(sales)")}
    if "cashier_id" not in columns:
        db.execute("ALTER TABLE sales ADD COLUMN cashier_id INTEGER REFERENCES users(id)")
    if "session_id" not in columns:
        db.execute("ALTER TABLE sales ADD COLUMN session_id INTEGER")
    db.execute("CREATE INDEX IF NOT EXISTS sales_session ON sales(cashier_id,session_id,created)")


def needs_owner(db):
    return not db.execute("SELECT 1 FROM users LIMIT 1").fetchone()


def username(data):
    name = data.get("username")
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{3,32}", name.strip()):
        raise ValueError("Nama pengguna harus 3–32 karakter, gunakan huruf, angka, titik, - atau _.")
    return name.strip().lower()


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3,
                          maxmem=64*1024*1024, dklen=32).hex()


def hash_password(password):
    if not isinstance(password, str) or not 12 <= len(password) <= 128 or not password.strip():
        raise ValueError("Gunakan kata sandi sepanjang 12–128 karakter.")
    salt = secrets.token_bytes(16)
    return f"scrypt-v1:{salt.hex()}:{derive(password, salt)}"


def matches(password, stored):
    if not isinstance(password, str) or len(password) > 128:
        return False
    _, salt, expected = stored.split(":")
    return secrets.compare_digest(derive(password, bytes.fromhex(salt)), expected)


def create_user(db, data, role):
    name = username(data)
    digest = hash_password(data.get("password"))
    try:
        db.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)", (name, digest, role))
    except sqlite3.IntegrityError as error:
        raise ValueError("Nama pengguna sudah digunakan.") from error
    return db.execute("SELECT id FROM users WHERE username=?", (name,)).fetchone()["id"]


def cookie_name(port):
    return f"kopiku_{port}"


def cookie(port, token):
    lifetime = MAX_SECONDS if token else 0
    return f"{cookie_name(port)}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={lifetime}"


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def session(db, headers, port):
    jar = SimpleCookie()
    try:
        jar.load(headers.get("Cookie", ""))
    except CookieError:
        return None
    token = jar.get(cookie_name(port))
    if not token:
        return None
    now = int(time.time())
    return db.execute("""SELECT u.id,u.username,u.role,s.id AS session_id,s.csrf
        FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND u.active=1
        AND s.created>? AND s.last_seen>?""",
        (token_hash(token.value), now-MAX_SECONDS, now-IDLE_SECONDS)).fetchone()


def public_session(user):
    return {"user": {k: user[k] for k in ("id", "username", "role", "session_id")},
            "csrf": user["csrf"], "discountLimit": DISCOUNT_LIMIT[user["role"]]}


def authorize(user, headers, owner=False):
    if not user or not secrets.compare_digest(headers.get("X-Kopiku-CSRF", "").encode(),
                                               user["csrf"].encode()):
        raise Denied(401, "Sesi berakhir atau akun berubah. Silakan masuk kembali.")
    if owner and user["role"] != "owner":
        raise Denied(403, "Hanya pemilik yang bisa mengakses fitur ini.")


def check_limit(db, name, now):
    db.execute("DELETE FROM login_failures WHERE attempted <= ?", (now-300,))
    attempts = db.execute("SELECT count(*),count(CASE WHEN name=? THEN 1 END) FROM login_failures",
                          (name,)).fetchone()
    if attempts[0] >= 30 or attempts[1] >= 5:
        raise Denied(429, "Terlalu banyak percobaan. Coba lagi dalam 5 menit.")


def sign_in(db, data, setup_code=None):
    # Pemanggil memegang BEGIN IMMEDIATE, termasuk saat membuat pemilik pertama.
    now = int(time.time())
    if setup_code is not None:
        if not needs_owner(db):
            raise Denied(403, "Akun pemilik sudah dibuat.")
        name = ":setup"
    else:
        name = username(data)
    check_limit(db, name, now)
    if setup_code is not None:
        code = data.get("code")
        if not setup_code or not isinstance(code, str) or not secrets.compare_digest(
                code.strip().encode(), setup_code.encode()):
            return failed(db, name, now)
        uid = create_user(db, data, "owner")
    else:
        row = db.execute("SELECT * FROM users WHERE username=?", (name,)).fetchone()
        dummy = "scrypt-v1:" + "00"*16 + ":" + "00"*32
        valid = matches(data.get("password"), row["password_hash"] if row else dummy)
        if not valid or not row or not row["active"]:
            return failed(db, name, now)
        uid = row["id"]
    db.execute("DELETE FROM login_failures WHERE name=?", (name,))
    db.execute("DELETE FROM sessions WHERE created<=? OR last_seen<=?", (now-MAX_SECONDS, now-IDLE_SECONDS))
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions(user_id,token_hash,csrf,created,last_seen) VALUES(?,?,?,?,?)",
               (uid, token_hash(token), secrets.token_urlsafe(32), now, now))
    return token


def failed(db, name, now):
    # Hanya jalur autentikasi gagal yang menyimpan penghitung ini.
    db.execute("INSERT INTO login_failures VALUES(?,?)", (name, now))
    db.commit()
    raise Denied(401, "Kode awal, nama pengguna, atau kata sandi tidak sesuai.")


def update_own_password(db, user, data):
    now = int(time.time())
    check_limit(db, user["username"], now)
    saved = db.execute("SELECT password_hash FROM users WHERE id=?", (user["id"],)).fetchone()
    if not matches(data.get("current"), saved["password_hash"]):
        failed(db, user["username"], now)
    change_password(db, user["id"], data.get("password"))


def manage_cashier(db, data):
    action = data.get("action")
    if action == "create":
        create_user(db, data, "cashier")
        return
    uid = data.get("id")
    if type(uid) is not int or not 0 < uid <= 2**31:
        raise ValueError("Pilih akun kasir.")
    account = db.execute("SELECT * FROM users WHERE id=? AND role='cashier'", (uid,)).fetchone()
    if not account:
        raise ValueError("Akun kasir tidak ditemukan.")
    if action == "status" and type(data.get("active")) is bool:
        db.execute("UPDATE users SET active=? WHERE id=?", (data["active"], uid))
    elif action == "reset":
        change_password(db, uid, data.get("password"))
    else:
        raise ValueError("Perubahan akun tidak valid.")
    db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))


def change_password(db, uid, password):
    digest = hash_password(password)
    db.execute("UPDATE users SET password_hash=? WHERE id=?", (digest, uid))
    db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
    db.execute("DELETE FROM login_failures WHERE name=(SELECT username FROM users WHERE id=?)", (uid,))
