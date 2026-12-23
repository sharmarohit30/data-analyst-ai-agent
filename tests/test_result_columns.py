"""Exercise the SQL-to-JSON boundary without opening an uploaded database."""
import sqlite3
import unittest

from app.query import _result_columns


class ResultColumnTests(unittest.TestCase):
    def test_duplicate_labels_keep_every_value_and_reserve_existing_suffixes(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        cursor = db.execute("SELECT 1 AS x, 2 AS x, NULL AS x_2, 4 AS x, 5 AS x_2")
        columns = _result_columns([item[0] for item in cursor.description])
        self.assertEqual(columns, ["x", "x_3", "x_2", "x_4", "x_2_2"])
        self.assertEqual(
            dict(zip(columns, cursor.fetchone())),
            {"x": 1, "x_3": 2, "x_2": None, "x_4": 4, "x_2_2": 5},
        )

    def test_distinct_aliases_are_unchanged(self):
        names = ["Gross sales", "gross sales", "地区", "地区_2"]
        self.assertEqual(_result_columns(names), names)
        self.assertEqual(_result_columns([]), [])
