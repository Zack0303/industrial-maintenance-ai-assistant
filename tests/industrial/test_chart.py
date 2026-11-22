import unittest
from industrial_mvp.chart import temperature_svg

class TrendChartTests(unittest.TestCase):
    def test_gaps_are_not_connected_and_singletons_are_visible(self):
        rows=[{'metric':'bearing_temp','source_timestamp':'2026-01-01T00:00:{:02d}Z'.format(t),'value':v} for t,v in [(0,60),(1,61),(4,62),(6,63)]]
        svg=temperature_svg(rows)
        self.assertEqual(svg.count('<polyline '),1)
        self.assertEqual(svg.count('<circle '),4)
        self.assertIn('Historical event time (UTC)',svg)
    def test_other_metrics_and_empty_data(self):
        self.assertIsNone(temperature_svg([]))
        self.assertIsNone(temperature_svg([{'metric':'run_state','source_timestamp':'2026-01-01T00:00:00Z','value':1}]))
