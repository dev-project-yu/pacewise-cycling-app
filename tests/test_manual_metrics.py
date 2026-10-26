"""Measured manual observations share the imported workout schema and analysis."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from app import main


class ManualMetricsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old = main.DB_PATH
        main.DB_PATH = Path(self.temp.name) / 'manual.db'
        self.client = TestClient(main.app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        main.DB_PATH = self.old
        self.temp.cleanup()

    def test_measured_roundtrip_profile_analysis_and_derived_metrics(self):
        # Final C is the same July-only profile used before alias remapping.
        uid = 'rider-c'
        before = self.client.get('/api/demo/users/' + uid).json()
        response = self.client.post('/api/demo/users/' + uid + '/workouts', json={
            'duration_min': 32.5, 'distance_km': 5, 'hr_mean': 145.5,
            'hr_max_observed': 170, 'hr_std': 8.5, 'altitude_gain_m': 12})
        self.assertEqual(response.status_code, 201, response.text)
        after = self.client.get('/api/demo/users/' + uid).json()
        record = after['workouts'][0]
        self.assertEqual(record['duration_min'], 32.5)
        self.assertAlmostEqual(record['avg_speed_kmh'], 60 * 5 / 32.5)
        self.assertEqual(record['hr_mean'], 145.5)
        self.assertEqual(record['hr_max_observed'], 170)
        self.assertEqual(after['baseline']['sample_count'], before['baseline']['sample_count'] + 1)
        self.assertEqual(after['summary']['weekly_minutes'], 32.5)
        self.assertEqual(after['summary']['distance_km'], 5)
        self.assertEqual(after['months'][0]['sessions'], 1)
        self.assertEqual(self.client.get('/api/workouts').json()['items'], [])
        self.assertIn('relative_analysis', record)

    def test_missing_values_stay_null_and_subjective_inputs_do_not_classify(self):
        response = self.client.post('/api/workouts', json={'duration_min': 12.5})
        self.assertEqual(response.status_code, 201)
        record = response.json()
        for field in ['distance_km','avg_speed_kmh','hr_mean','hr_max_observed']:
            self.assertIsNone(record[field], field)
        self.assertEqual(record['intensity'], 'unknown')
        summary = self.client.get('/api/summary').json()
        self.assertEqual(summary['weekly_minutes'], 12.5)
        self.assertIsNone(summary['distance_km'])
        self.assertNotIn('rpe',record)
        self.assertNotIn('talk',record)

    def test_invalid_observations_rejected(self):
        for fields in [{'distance_km':-1}, {'hr_mean':170,'hr_max_observed':150},
                       {'duration_min':0}, {'hr_std':-1}, {'hr_mean':10}, {'hr_mean':250}, {'distance_km':1000}, {'elapsed_duration_min':20}, {'moving_duration_min':40}, {'start_utc':'2099-01-01T00:00:00+00:00'}, {'start_utc':'2020-01-01T12:00:00'}]:
            self.assertEqual(self.client.post('/api/workouts', json={'duration_min':30, **fields}).status_code, 422)

    def test_migration_preserves_legacy_rows_and_is_idempotent(self):
        with main.db() as c:
            c.execute('DROP TABLE workouts')
            c.execute("""CREATE TABLE workouts(id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,activity TEXT NOT NULL,minutes INTEGER NOT NULL,
                rpe INTEGER NOT NULL,talk TEXT NOT NULL,note TEXT NOT NULL DEFAULT '',
                intensity TEXT NOT NULL,conflict INTEGER NOT NULL DEFAULT 0)""")
            c.execute("INSERT INTO workouts(created_at,activity,minutes,rpe,talk,note,intensity) VALUES ('2020-01-01T00:00:00+00:00','running',30,8,'words','keep','vigorous')")
        main.init_db()
        main.init_db()
        self.assertEqual(self.client.get('/api/workouts').json()['items'],[])
        with main.db() as c:
            record=dict(c.execute('SELECT * FROM workouts WHERE id=1').fetchone())
        self.assertEqual((record['id'],record['rpe'],record['talk'],record['note']),(1,8,'words','keep'))
        response = self.client.post('/api/workouts', json={'duration_min':12.5})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()['id'], 2)
