import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from packing import connect, pack, seed


class Packing(unittest.TestCase):
    def setUp(self):
        self.db = connect()
        self.addCleanup(self.db.close)
        seed(self.db)

    def snapshot(self):
        return list(self.db.iterdump())

    def test_lost_response(self):
        original = pack(self.db, "A17", "K1")
        before = self.snapshot()
        self.assertEqual(original, ("A17", "K1", "R3"))
        self.assertEqual(original, pack(self.db, "A17", "K1"))
        self.assertEqual(before, self.snapshot())
        self.assertEqual(dict(self.db.execute("SELECT * FROM stock")), {"cap": 0, "atomizer": 1})
        self.assertEqual(dict(self.db.execute("SELECT sku,delta FROM movement")), {"cap": -1, "atomizer": -1})

    def test_reused_identifiers(self):
        pack(self.db, "A17", "K1")
        before = self.snapshot()
        for args in [("A17", "K2"), ("B20", "K1")]:
            with self.assertRaisesRegex(ValueError, "conflict"):
                pack(self.db, *args)
        self.assertEqual(before, self.snapshot())

    def test_late_shortage_rolls_back_first_item(self):
        pack(self.db, "A17", "K1")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "shortage"):
            pack(self.db, "B20", "K2")
        self.assertEqual(before, self.snapshot())

    def test_unknown_or_incomplete(self):
        self.db.execute("DELETE FROM needs")
        before = self.snapshot()
        for args in [("X", "K"), ("A17", "K"), ("A17", " ")]:
            with self.assertRaises(ValueError):
                pack(self.db, *args)
        self.assertEqual(before, self.snapshot())

    def test_two_stations_one_cap(self):
        with tempfile.TemporaryDirectory() as folder:
            path = folder + "/lab.db"
            db = connect(path)
            seed(db)
            gate = Barrier(2, timeout=5)

            def attempt(order):
                worker = connect(path)
                try:
                    gate.wait()
                    return pack(worker, order, order)[0]
                except ValueError as error:
                    return str(error)
                finally:
                    worker.close()

            with ThreadPoolExecutor(2) as pool:
                outcomes = list(pool.map(attempt, ["A17", "B20"]))
            winner, = db.execute("SELECT order_id FROM receipt").fetchone()
            self.assertCountEqual(outcomes, [winner, "shortage"])
            self.assertEqual(dict(db.execute("SELECT * FROM stock")), {"atomizer": 1, "cap": 0})
            self.assertEqual(list(db.execute("SELECT order_id, COUNT(*) FROM movement GROUP BY order_id")), [(winner, 2)])
            db.close()
