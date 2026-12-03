from datetime import date
import unittest

from fitness_ui import weekly_training_data, weight_axis_domain


class WeightChartTests(unittest.TestCase):
    def test_constant_weight_gets_readable_three_kg_range(self):
        self.assertEqual(weight_axis_domain([75, 75]), (73.5, 76.5))

    def test_small_changes_are_not_flattened_by_zero_based_scale(self):
        low, high = weight_axis_domain([74.8, 75.2, 75.0])
        self.assertEqual(high - low, 3.0)
        self.assertGreater(low, 70)

    def test_larger_range_keeps_padding(self):
        low, high = weight_axis_domain([70, 80])
        self.assertLess(low, 70)
        self.assertGreater(high, 80)

    def test_invalid_values_are_ignored(self):
        self.assertEqual(weight_axis_domain([None, 'invalid', 80]), (78.5, 81.5))


class TrainingChartTests(unittest.TestCase):
    def test_sparse_training_still_has_six_week_scale(self):
        frame = weekly_training_data(
            [{'day': '2026-11-23', 'minutes': 135}],
            today=date(2026, 12, 3),
        )
        self.assertEqual(len(frame), 6)
        self.assertEqual(frame['Minutes'].sum(), 135)
        self.assertEqual(frame.iloc[-1]['Status'], 'This week')

    def test_invalid_training_rows_do_not_break_scale(self):
        frame = weekly_training_data(
            [{'day': 'invalid', 'minutes': 'invalid'}],
            today=date(2026, 12, 3),
        )
        self.assertEqual(frame['Minutes'].tolist(), [0, 0, 0, 0, 0, 0])


if __name__ == '__main__':
    unittest.main()
