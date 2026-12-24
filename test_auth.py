"""Tes HTTP dan migrasi hanya menggunakan database sementara."""
from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import threading
import unittest
from uuid import uuid4

import app
import auth


class Client:
    def __init__(self, server):
        self.port = server.server_port
        self.cookie = self.csrf = ""

    def request(self, path, data=None, *, expected=200, headers=None):
        hdr = {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.port}",
               "Cookie": self.cookie, "X-Kopiku-CSRF": self.csrf}
        hdr.update(headers or {})
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=10)) as conn:
            conn.request("GET" if data is None else "POST", "/api/"+path,
                         None if data is None else json.dumps(data), hdr)
            res = conn.getresponse()
            body = json.loads(res.read())
            if res.status != expected:
                raise AssertionError(f"{path}: HTTP {res.status} (expected {expected})")
            if res.getheader("Set-Cookie"):
                cookie = res.getheader("Set-Cookie")
                if "HttpOnly" not in cookie or "SameSite=Strict" not in cookie:
                    raise AssertionError("Cookie flags missing")
                self.cookie = cookie.split(";")[0]
            if path == "session":
                self.csrf = body.get("csrf", "")
            return body

    def login(self, credentials):
        self.request("login", credentials)
        return self.request("session")["user"]


def order(percent=0):
    return dict(requestId=str(uuid4()), method="Tunai", service="Makan di sini",
                items=[dict(id=1, qty=1, name="Es Kopi Susu", price=22000)],
                percent=percent, total=22000-220*percent, paid=22000)


class TestAccounts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.db = Path(directory.name)/"temp.db"
        cls.server = app.serve(0, cls.db)
        cls.addClassCleanup(cls.server.server_close)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.server.shutdown)
        cls.admin = Client(cls.server)
        cls.credentials = dict(username="owner", password=secrets.token_hex(12))
        assert cls.admin.request("session")["setup"]
        cls.admin.request("setup", dict(cls.credentials, code=""), expected=401)
        cls.admin.request("setup", dict(cls.credentials, code=cls.server.setup_code))
        assert cls.admin.request("session")["user"]["role"] == "owner"

    def cashier(self):
        info = dict(username="test_"+secrets.token_hex(3), password=secrets.token_hex(12))
        users = self.admin.request("users", dict(info, action="create", role="owner"))
        uid = next(u["id"] for u in users if u["username"] == info["username"])
        client = Client(self.server)
        user = client.login(info)
        self.assertEqual(user["role"], "cashier")
        self.assertEqual(uid, user["id"])
        return client, uid, info

    def test_login_required_and_bootstrap_closed(self):
        client = Client(self.server)
        self.assertFalse(client.request("session")["setup"])
        client.request("setup", dict(self.credentials, code=self.server.setup_code), expected=403)
        for endpoint in ["users", "report", "menu", "sales"]:
            client.request(endpoint, expected=401)
            client.request(endpoint, {}, expected=401)
        self.admin.request("menu", {}, headers={"Origin":"null"}, expected=403)
        self.admin.request("menu", {}, headers={"X-Kopiku-CSRF":""}, expected=401)

    def test_cashier_scope(self):
        cashier, uid, info = self.cashier()
        for endpoint in ["report","users"]:
            cashier.request(endpoint, expected=403)
        for endpoint in ["users","menu"]:
            cashier.request(endpoint, {"role":"owner"}, expected=403)
        cashier.request("sales", order(11), expected=403)
        cashier.request("sales", order(100), expected=403)
        payload = dict(order(10), cashier="owner", cashier_id=1)
        receipt = cashier.request("sales", payload)
        self.assertEqual(receipt["cashier"], info["username"])
        self.assertEqual(cashier.request("sales", payload), receipt)
        other = Client(self.server)
        other.login(info)
        self.assertEqual(other.request("sales"), [])
        other.request("sales", payload, expected=400)
        self.admin.request("sales", order(20))
        self.assertEqual(cashier.request("sales?role=owner"), [receipt])
        self.assertIn(receipt, self.admin.request("report"))
        with closing(app.connect(self.db)) as db:
            row = db.execute("SELECT cashier_id FROM sales WHERE id=?", (receipt["id"],)).fetchone()
            self.assertEqual(row[0], uid)

    def test_reset_and_disable(self):
        cashier, uid, info = self.cashier()
        self.admin.request("users", dict(action="status", id=1, active=False), expected=400)
        self.admin.request("users", dict(action="status", id=uid, active=False))
        cashier.request("menu", expected=401)
        cashier.request("login", info, expected=401)
        self.admin.request("users", dict(action="status", id=uid, active=True))
        cashier.request("menu", expected=401)
        cashier.login(info)
        password = secrets.token_hex(12)
        self.admin.request("users", dict(action="reset", id=uid, password=password))
        cashier.request("sales", expected=401)
        cashier.request("login", info, expected=401)
        cashier.login(dict(info, password=password))

    def test_logout_expiry_and_password(self):
        cashier, uid, info = self.cashier()
        cookie = cashier.cookie
        cashier.request("logout", {})
        cashier.request("menu", headers={"Cookie":cookie}, expected=401)
        cashier.login(info)
        with closing(app.connect(self.db)) as db, db:
            db.execute("UPDATE sessions SET last_seen=0 WHERE user_id=?", (uid,))
        cashier.request("menu", expected=401)
        cashier.login(info)
        password = secrets.token_hex(12)
        cashier.request("password", dict(current=info["password"], password=password))
        cashier.request("menu", expected=401)
        cashier.login(dict(info, password=password))
        with closing(app.connect(self.db)) as db:
            self.assertNotIn(password, db.execute("SELECT password_hash FROM users WHERE id=?", (uid,)).fetchone()[0])

    def test_rate_limit(self):
        client = Client(self.server)
        for status in [401]*5+[429]:
            client.request("login", dict(username="testing", password="invalid"), expected=status)


class TestUpgrade(unittest.TestCase):
    def test_legacy(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"old.sqlite3"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE sales(id INTEGER PRIMARY KEY,created TEXT,request_id TEXT UNIQUE,request TEXT,receipt TEXT)")
                db.execute("INSERT INTO sales VALUES(1,datetime('now','localtime'),'test','{}','{}')")
            app.initialize(path)
            app.initialize(path)
            self.assertEqual(len(list(Path(folder).glob("*.bak"))), 1)
            with closing(app.connect(path)) as db:
                self.assertIsNone(db.execute("SELECT cashier_id FROM sales").fetchone()[0])
                self.assertEqual(len(app.list_sales(db, {"role":"owner"}, "")), 1)
                cashier = {"role":"cashier","id":2,"session_id":3}
                self.assertEqual(app.list_sales(db, cashier, ""), [])
