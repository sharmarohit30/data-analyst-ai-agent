"""Guard against data loss during automatic date inference."""
import unittest

import pandas as pd

from app.datasets import _infer_date_columns


class DateInferenceTests(unittest.TestCase):
    def test_mixed_dates_keep_original_text_and_nulls(self):
        # Nine valid dates would have exceeded the former 85% cutoff.
        frame = pd.DataFrame({"order_date": ["2025-01-02"] * 9 + ["pending", None]})
        expected = frame.copy()
        pd.testing.assert_frame_equal(_infer_date_columns(frame), expected)

    def test_only_date_fields_with_valid_non_null_values_convert(self):
        frame = pd.DataFrame({
            "OrderDate": ["2025-02-03", None],
            "reference": ["2025-02-03", None],
            "empty_time": [None, None],
        })
        result = _infer_date_columns(frame.copy())
        self.assertEqual(result.loc[0, "OrderDate"], pd.Timestamp("2025-02-03"))
        self.assertTrue(pd.isna(result.loc[1, "OrderDate"]))
        for name in ("reference", "empty_time"):
            pd.testing.assert_series_equal(result[name], frame[name])
