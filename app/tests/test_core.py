"""Cycling replaces subjective running classification with measured observations."""
import tempfile,unittest,sqlite3
from pathlib import Path
from fastapi.testclient import TestClient
from app import main
class CoreTests(unittest.TestCase):
 def test_sqlite_roundtrip(self):
  previous=main.DB_PATH
  with tempfile.TemporaryDirectory() as d:
   main.DB_PATH=Path(d)/'test.db'
   try:
    with TestClient(main.app) as c:
     self.assertEqual(c.get('/api/health').json()['sport'],'cycling')
     r=c.post('/api/workouts',json={'duration_min':25,'distance_km':10,'note':'test'})
     self.assertEqual(r.status_code,201,r.text);self.assertEqual(r.json()['avg_speed_kmh'],24)
     self.assertEqual(c.get('/api/summary').json()['weekly_minutes'],25)
     self.assertEqual(c.delete('/api/workouts/'+str(r.json()['id'])).status_code,200)
     self.assertEqual(c.get('/api/summary').json()['weekly_minutes'],0)
   finally:main.DB_PATH=previous
 def test_no_subjective_or_running_inputs(self):
  for data in [{'activity':'running'},{'rpe':5},{'talk':'words'},{'workout_type':'INTENSIVE'}]:
   with self.assertRaises(ValueError):main.WorkoutIn(duration_min=30,**data)
 def test_missing_measurements_are_unavailable(self):
  x=main.WorkoutIn(duration_min=30);self.assertIsNone(x.distance_km);self.assertIsNone(x.hr_mean)
