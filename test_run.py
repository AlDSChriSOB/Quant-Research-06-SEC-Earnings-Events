import unittest,json
from datetime import date,datetime
from run import DIR, first_session, render
class Tests(unittest.TestCase):
    def test_acceptance_gate(self):
        days=[date(2025,1,3),date(2025,1,6),date(2025,1,7)]
        self.assertEqual(first_session(days,datetime.fromisoformat('2025-01-06T13:20:00+00:00')),1)
        self.assertEqual(first_session(days,datetime.fromisoformat('2025-01-06T22:20:00+00:00')),2)
        self.assertIsNone(first_session(days,datetime.fromisoformat('2025-01-06T17:20:00+00:00')))
    def test_frozen_report(self):
        r=json.loads((DIR/'metrics.json').read_text())
        self.assertEqual(r['all']['events'], r['early_2021_to_2023']['events']+r['later_2024_to_2025']['events'])
        self.assertEqual(r['all']['events'],81)
        self.assertIn('index', (DIR/'index.html').name)
        self.assertIn('81 SEC Item 2.02',render(r))
if __name__=='__main__':unittest.main()
