import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import inventory


class InventoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        database = patch.object(inventory, "DB", Path(folder.name) / "test.db")
        database.start()
        self.addCleanup(database.stop)

    def test_parallel_delivery_only_charges_once(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: inventory.reserve("A", "LAPTOP", 2), range(8)))
        self.assertEqual(len({key for key, _ in results}), 1)
        self.assertEqual(sum(created for _, created in results), 1)
        inventory.reserve("B", "LAPTOP", 3)
        with self.assertRaises(inventory.OutOfStock):
            inventory.reserve("C", "LAPTOP", 1)

    def test_conflicting_order_id(self):
        inventory.reserve("A", "LAPTOP", 2)
        with self.assertRaises(ValueError):
            inventory.reserve("A", "LAPTOP", 1)

    def test_rejection_preserves_stock(self):
        with self.assertRaises(inventory.OutOfStock):
            inventory.reserve("A", "LAPTOP", 6)
        self.assertTrue(inventory.reserve("B", "LAPTOP", 5)[1])

    def test_invalid_quantities(self):
        for qty in (True, 0, -1, 1.5, "2", None):
            with self.subTest(qty=qty), self.assertRaises(ValueError):
                inventory.reserve("A", "LAPTOP", qty)
