import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from resumen import distance_m, statistics


class SummaryTest(unittest.TestCase):
    def test_antimeridian_is_short(self):
        self.assertAlmostEqual(distance_m((0, 179.999), (0, -179.999)), 222.4, places=1)

    def test_separate_tracks_and_gaps_are_not_joined(self):
        data = {'routes': [
            {'logs': 'FLY001', 'seconds': 10, 'points': [[0, 0, 3], [0, .001, 12], None, [42, 4, 8]]},
            {'logs': 'FLY002', 'seconds': 5, 'points': [[25, 30], [25, 30]]},
        ]}
        a, b = statistics(data)
        self.assertEqual(a['distancia_gps_m'], 111.2)
        self.assertEqual(a['altura_relativa_max_m'], 12)
        self.assertEqual(b['distancia_gps_m'], 0)
        self.assertIsNone(b['altura_relativa_max_m'])

    def test_demo_csv_omits_coordinates_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / 'summary.csv'
            script = Path(__file__).with_name('resumen.py')
            cmd = [sys.executable, str(script), '--demo', '--csv', str(output)]
            subprocess.run(cmd, check=True, capture_output=True, timeout=5)
            with output.open(encoding='utf-8') as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 3)
            self.assertNotIn('latitud', rows[0])
            self.assertNotIn('longitud', rows[0])
            self.assertEqual(subprocess.run(cmd, capture_output=True, timeout=5).returncode, 2)


if __name__ == '__main__':
    unittest.main()
