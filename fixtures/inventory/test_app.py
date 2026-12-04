import sqlite3
import unittest
import os
import importlib
from unittest.mock import patch

import app


class InventoryTests(unittest.TestCase):
    def test_count(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE inventory (item TEXT)")
            self.assertEqual(app.count_items(db.cursor()), 0)
            db.execute("INSERT INTO inventory VALUES (?)", ("notebook",))
            self.assertEqual(app.count_items(db.cursor()), 1)

    def test_label(self):
        self.assertEqual(app.label(), "inventory")

    def test_token_comes_from_environment(self):
        with patch.dict(os.environ, {"LAB_TOKEN": "configured-locally"}):
            self.assertEqual(importlib.reload(app).LAB_TOKEN, "configured-locally")
