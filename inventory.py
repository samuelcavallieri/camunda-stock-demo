"""One product and one reservation per order, stored locally."""
import os
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

DB = Path(os.getenv("STOCK_DB", "data/stock.db"))


class OutOfStock(Exception):
    pass


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS inventory (
            sku TEXT PRIMARY KEY, available INTEGER NOT NULL CHECK(available >= 0)
        );
        INSERT OR IGNORE INTO inventory VALUES ('LAPTOP', 5);
        CREATE TABLE IF NOT EXISTS reservations (
            order_id TEXT PRIMARY KEY, sku TEXT NOT NULL,
            quantity INTEGER NOT NULL, reservation_id TEXT UNIQUE NOT NULL
        );
    """)
    return db


def reserve(order_id, sku, quantity):
    if not isinstance(order_id, str) or not order_id.strip():
        raise ValueError("Missing order ID")
    if sku != "LAPTOP" or type(quantity) is not int or quantity <= 0:
        raise ValueError("Expected LAPTOP and a positive whole quantity")

    with closing(connect()) as db, db:
        # Lock before reading so two deliveries cannot both reserve the same order.
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute(
            "SELECT sku, quantity, reservation_id FROM reservations WHERE order_id=?",
            (order_id,),
        ).fetchone()
        if previous:
            if previous[:2] != (sku, quantity):
                raise ValueError("Order ID already used for a different request")
            return previous[2], False

        available = db.execute("SELECT available FROM inventory WHERE sku=?", (sku,)).fetchone()[0]
        if quantity > available:
            raise OutOfStock(f"Requested {quantity}, available {available}")
        reservation = uuid.uuid4().hex
        db.execute("UPDATE inventory SET available=available-? WHERE sku=?", (quantity, sku))
        db.execute("INSERT INTO reservations VALUES (?, ?, ?, ?)",
                   (order_id, sku, quantity, reservation))
        return reservation, True


if __name__ == "__main__":
    with closing(connect()) as db:
        print("Available laptops:", db.execute("SELECT available FROM inventory").fetchone()[0])
        for row in db.execute("SELECT order_id, quantity, reservation_id FROM reservations"):
            print("Order: %s | Units: %s | Reservation: %s" % row)
