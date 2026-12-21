"""Run with python -m unittest discover -s tests -p test_demo_matrix.py.

Check demo SQL results on a fixed SQLite fixture using portable aggregates.
These 50 template cases are regression coverage, not a model accuracy score.
"""
import sqlite3
import unittest

from app.agent import _fallback_query


class DemoMatrix(unittest.TestCase):
    def test_metric_selection_and_aggregation(self):
        metrics = ("revenue", "units", "profit", "cost", "price")
        columns = [{"name": "region", "type": "VARCHAR"}] + [
            {"name": name, "type": "INTEGER"} for name in metrics
        ]
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE data(region TEXT, revenue INT, units INT, profit INT, cost INT, price INT)")
        db.executemany("INSERT INTO data VALUES (?, ?, ?, ?, ?, ?)", [
            ("North", 10, 2, -3, 13, 5),
            ("North", 30, 3, 9, 21, 10),
            ("South", 36, 9, 12, 24, 4),
        ])
        for index, metric in enumerate(metrics):
            north = (40, 5, 6, 34, 15)[index]
            south = (36, 9, 12, 24, 4)[index]
            total = north + south
            sums = sorted([("North", north), ("South", south)], key=lambda x: -x[1])
            means = sorted([("North", north / 2), ("South", south)], key=lambda x: -x[1])
            cases = [
                ("total {}", [(total,)]), ("sum of {}", [(total,)]),
                ("average {}", [(total / 3,)]), ("mean {}", [(total / 3,)]),
                ("maximum {}", [((36, 9, 12, 24, 10)[index],)]),
                ("minimum {}", [((10, 2, -3, 13, 4)[index],)]),
                ("total {} by region", sums), ("{} per region", sums),
                ("average {} by region", means), ("mean {} per region", means),
            ]
            for template, expected in cases:
                question = template.format(metric)
                with self.subTest(question=question):
                    sql, _ = _fallback_query({"columns": columns}, question)
                    self.assertEqual(db.execute(sql).fetchall(), expected, sql)
