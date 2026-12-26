"""Fictional packing station. One order represents one approved bottle."""
import sqlite3


def connect(path=":memory:"):
    db = sqlite3.connect(path, timeout=5, isolation_level=None)
    db.execute("PRAGMA foreign_keys = ON")
    return db


def seed(db):
    db.executescript("""
        CREATE TABLE stock(sku TEXT PRIMARY KEY, units INTEGER NOT NULL CHECK(units >= 0));
        CREATE TABLE orders(id TEXT PRIMARY KEY, revision TEXT NOT NULL);
        CREATE TABLE needs(
            revision TEXT, sku TEXT REFERENCES stock, units INTEGER NOT NULL CHECK(units > 0),
            PRIMARY KEY(revision, sku)
        );
        CREATE TABLE receipt(
            order_id TEXT PRIMARY KEY REFERENCES orders, request_id TEXT UNIQUE NOT NULL,
            revision TEXT NOT NULL
        );
        CREATE TABLE movement(
            order_id TEXT REFERENCES receipt, sku TEXT REFERENCES stock,
            delta INTEGER NOT NULL CHECK(delta < 0), PRIMARY KEY(order_id, sku)
        );
        INSERT INTO stock VALUES ('atomizer', 2), ('cap', 1);
        INSERT INTO orders VALUES ('A17', 'R3'), ('B20', 'R3');
        INSERT INTO needs VALUES ('R3', 'atomizer', 1), ('R3', 'cap', 1);
    """)


def pack(db, order, request):
    """Return the original receipt on replay. Reject ambiguous retries."""
    if any(not isinstance(x, str) or not x.strip() for x in (order, request)):
        raise ValueError("missing identifier")
    db.execute("BEGIN IMMEDIATE")
    try:
        prior = db.execute(
            "SELECT order_id, request_id, revision FROM receipt "
            "WHERE order_id=? OR request_id=?", (order, request)
        ).fetchall()
        if prior:
            if len(prior) != 1 or prior[0][:2] != (order, request):
                raise ValueError("conflict")
            result = prior[0]
        else:
            row = db.execute("SELECT revision FROM orders WHERE id=?", (order,)).fetchone()
            if not row:
                raise ValueError("unknown order")
            result = (order, request, row[0])
            items = db.execute(
                "SELECT sku, units FROM needs WHERE revision=? ORDER BY sku", row
            ).fetchall()
            if not items:
                raise ValueError("missing requirements")
            db.execute("INSERT INTO receipt VALUES (?, ?, ?)", result)
            for sku, units in items:
                changed = db.execute(
                    "UPDATE stock SET units=units-? WHERE sku=? AND units>=?",
                    (units, sku, units)
                )
                if changed.rowcount != 1:
                    raise ValueError("shortage")
                db.execute("INSERT INTO movement VALUES (?, ?, ?)", (order, sku, -units))
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


if __name__ == "__main__":
    station = connect()
    seed(station)
    for args in [("A17", "K1"), ("A17", "K1"), ("B20", "K2")]:
        try:
            print(args, pack(station, *args))
        except ValueError as error:
            print(args, error)
        print(dict(station.execute("SELECT * FROM stock")))
    station.close()
