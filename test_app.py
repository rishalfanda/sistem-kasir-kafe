"""Tes dengan database sementara. Jalankan python -m unittest -v."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from uuid import uuid4

import app


class TestKasir(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.db"
        app.initialize(self.path)
        with closing(app.connect(self.path)) as db, db:
            db.execute("INSERT INTO users(username,password_hash,role) VALUES('uji','disabled','cashier')")
        self.user = dict(id=1, username="uji", role="cashier", session_id=1)
        self.data = dict(requestId=str(uuid4()), method="Tunai", service="Makan di sini",
                         items=[dict(id=1, qty=2, name="Es Kopi Susu", price=22000)],
                         percent=10, total=39600, paid=50000)

    def pay(self, **changes):
        with closing(app.connect(self.path)) as db, db:
            return app.checkout(db, self.data | changes, self.user)

    def test_cash(self):
        sale = self.pay()
        self.assertEqual((sale["subtotal"], sale["discount"], sale["change"]), (44000, 4400, 10400))

    def test_input_checks(self):
        for patch in (dict(total=1), dict(paid=39599), dict(items=[]), dict(percent=101),
                      dict(items=self.data["items"]*2), dict(percent=-10), dict(method="lainnya")):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.pay(**patch)
        for patch in (dict(price=1), dict(id=1000), dict(qty=0), dict(qty=True), dict(qty=-1)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.pay(items=[self.data["items"][0] | patch])
        self.assertEqual(self.pay()["id"], 1)

    def test_payment_confirmation(self):
        with self.assertRaises(ValueError):
            self.pay(method="QRIS", paid=39600)
        self.assertEqual(self.pay(method="QRIS", paid=39600, confirmed=True)["change"], 0)

    def test_retry(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids = list(pool.map(lambda _: self.pay()["id"], range(4)))
        self.assertEqual(ids, [1, 1, 1, 1])
        with self.assertRaises(ValueError):
            self.pay(paid=60000)

    def test_menu_change(self):
        sale = self.pay()
        with closing(app.connect(self.path)) as db, db:
            app.save_product(db, dict(id=1, name="Kopi", price=29000, available=True, category="Kopi"))
        self.assertEqual(self.pay(), sale)
        with self.assertRaises(ValueError):
            self.pay(requestId=str(uuid4()))

    def test_sold_out(self):
        with closing(app.connect(self.path)) as db, db:
            db.execute("UPDATE products SET available=0 WHERE id=1")
        with self.assertRaises(ValueError):
            self.pay()
