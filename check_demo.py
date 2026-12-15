"""Run with the deployed local process and no other workers or pending orders."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from contextlib import contextmanager, closing

import inventory
from demo import CamundaClient, start


@contextmanager
def worker(*flags):
    process = subprocess.Popen([sys.executable, "worker.py", *flags])
    try:
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)


def wait_for(key, end):
    deadline = time.monotonic() + 55
    resource = "incidents" if end == "incident" else "element-instances"
    request = urllib.request.Request(
        f"http://localhost:8080/v2/{resource}/search",
        data=json.dumps({"filter": {"processInstanceKey": key}}).encode(),
        headers={"Content-Type": "application/json"},
    )
    while time.monotonic() < deadline:
        with urllib.request.urlopen(request, timeout=5) as response:
            items = json.load(response)["items"]
        for item in items:
            if end == "incident" and item["state"] == "ACTIVE":
                return
            if item.get("elementId") == end and item["state"] == "COMPLETED":
                return
        time.sleep(0.5)
    raise TimeoutError(f"Expected {end} for {key}: {items}")


def snapshot():
    with closing(inventory.connect()) as db:
        return (db.execute("SELECT available FROM inventory").fetchone()[0],
                dict(db.execute("SELECT order_id, reservation_id FROM reservations")))


def run(client):
    prefix = uuid.uuid4().hex[:8]
    for name, qty, failures, end, balance in [
        ("success", 2, 0, "Confirmed", 3),
        ("shortage", 10, 0, "Rejected", 3),
        ("retry", 1, 2, "Confirmed", 2),
        ("incident", 1, 3, "incident", 2),
    ]:
        order_id = f"{prefix}-{name}"
        with worker("--failures", str(failures)):
            key = start(client, order_id, qty)
            wait_for(key, end)
            available, reservations = snapshot()
            assert available == balance
            assert (order_id in reservations) == (end == "Confirmed")
            print("PASS", name, key, flush=True)

    order_id = f"{prefix}-crash"
    with worker("--crash") as process:
        key = start(client, order_id, 1)
        assert process.wait(timeout=30) == 42
    before = snapshot()
    assert before[0] == 1 and order_id in before[1]
    with worker():
        wait_for(key, "Confirmed")
    assert snapshot() == before
    print("PASS crash recovery", key, before[1][order_id])


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        inventory.DB = inventory.Path(folder) / "check.db"
        os.environ["STOCK_DB"] = str(inventory.DB)
        with CamundaClient() as client:
            run(client)
