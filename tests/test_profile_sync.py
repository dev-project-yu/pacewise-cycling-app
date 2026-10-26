"""Cycling import persistence, history and chronology regression."""
import json,sqlite3,tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from fastapi.testclient import TestClient
from app import main
from app.cycling_store import initialize
from app.profile_analysis import analyze
class SyncTests(unittest.TestCase):
 def test_repeat_import_preserves_all_manual_and_legacy_rows(self):
  old=main.DB_PATH
  with tempfile.TemporaryDirectory() as temp:
   main.DB_PATH=Path(temp)/'test.db'
   try:
    with TestClient(main.app) as c:
     occurred=(datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat()
     mine_response=c.post('/api/workouts',json={'duration_min':30,'note':'mine','start_utc':occurred})
     self.assertEqual(mine_response.status_code,201,mine_response.text)
     mine=mine_response.json()
     before=c.get('/api/demo/users/rider-c').json()
     added=c.post('/api/demo/users/rider-c/workouts',json={'duration_min':33,'distance_km':12,'hr_mean':145,'note':'real current ride','start_utc':occurred})
     self.assertEqual(added.status_code,201,added.text)
     after=c.get('/api/demo/users/rider-c').json()
     self.assertEqual(after['analysis']['mode'],'live');self.assertEqual(after['summary']['weekly_minutes'],33)
     self.assertEqual(after['summary']['total_sessions'],before['summary']['total_sessions']+1)
     self.assertEqual(after['report']['baseline']['metrics']['avg_speed_kmh']['count'],1)
     self.assertEqual(after['report']['heart_rate_speed']['matches'],[])
     self.assertEqual(after['months'][0]['sessions'],1)
     self.assertEqual(c.get('/api/workouts').json()['items'][0]['note'],'mine')
     with main.db() as db:
      rows=db.execute('SELECT * FROM workouts ORDER BY id').fetchall()
      seed=json.loads((main.ROOT/'data/cycling_seed.json').read_text())
      initialize(db,seed);initialize(db,seed)
      self.assertEqual(db.execute('SELECT * FROM workouts ORDER BY id').fetchall(),rows)
      self.assertEqual(db.execute('SELECT count(*) FROM cycling_workouts').fetchone()[0],sum(len(p['workouts']) for p in seed['profiles']))
     rid=added.json()['id']
     self.assertEqual(c.delete('/api/workouts/'+str(rid)).status_code,404)
     self.assertEqual(c.delete('/api/demo/users/rider-b/workouts/'+str(rid)).status_code,404)
     self.assertEqual(c.delete('/api/demo/users/rider-c/workouts/'+str(rid)).status_code,200)
     self.assertEqual(c.get('/api/demo/users/rider-c').json()['analysis']['mode'],'demo')
   finally:main.DB_PATH=old
 def test_replay_api_excludes_later_records(self):
  with TestClient(main.app) as c:
   full=c.get('/api/demo/users/rider-c').json();cutoff=full['trend'][4]['end_utc']
   d=c.get('/api/demo/users/rider-c',params={'as_of':cutoff}).json()
   self.assertEqual(len(d['workouts']),5);self.assertEqual(d['baseline']['sample_count'],5)
   self.assertEqual(d['analysis']['excluded_future_count'],len(full['workouts'])-5)
   self.assertTrue(all(w['start_utc']<=cutoff for w in d['workouts']))
   self.assertEqual(d['trend'][0]['relative_analysis']['baseline_sessions'],0)
   self.assertEqual(c.get('/api/demo/users/rider-c',params={'as_of':'bad'}).status_code,422)
 def test_source_owner_cannot_change_silently(self):
  seed=json.loads((main.ROOT/'data/cycling_seed.json').read_text())
  with sqlite3.connect(':memory:') as c:
   initialize(c,seed);seed['profiles'][0]['source_user_id']='different-account'
   with self.assertRaises(ValueError):initialize(c,seed)

class ChronologyTests(unittest.TestCase):
    def record(self,day,hr=150,source='imported'):
        return {'date':day,'start_utc':day+'T12:00:00+00:00','workout_id':day,'source':source,'duration_min':30,'hr_mean':hr,'avg_speed_kmh':20}

    def test_live_excludes_future_demo_and_does_not_fix_anchor_to_demo_end(self):
        now=datetime(2026,10,21,14,tzinfo=timezone.utc)
        result=analyze([self.record('2026-10-20',source='manual'),self.record('2026-10-22',hr=250)],now=now)
        self.assertEqual(result['cutoff'],now)
        self.assertEqual(result['baseline']['heart_rate'],150)
        self.assertEqual(result['excluded_future_count'],1)

    def test_stale_real_records_do_not_create_fresh_training_week(self):
        result=analyze([self.record('2025-01-01',source='manual')],now=datetime(2026,10,21,tzinfo=timezone.utc))
        self.assertEqual(result['window'],[])
        self.assertGreater(result['freshness_days'],365)

    def test_replay_within_same_day_uses_exact_timestamp(self):
        earlier=self.record('2026-10-21');later={**earlier,'start_utc':'2026-10-21T18:00:00+00:00','workout_id':'late','hr_mean':230}
        result=analyze([earlier,later],as_of='2026-10-21T15:00:00+00:00')
        self.assertEqual(result['baseline']['heart_rate'],150)
        self.assertEqual(len(result['workouts']),1)

    def test_same_month_across_different_years_stays_separate(self):
        result=analyze([self.record('2025-10-21'),self.record('2026-10-21')])
        self.assertEqual([g['month'] for g in result['months']],['2026-10','2025-10'])

class CompletedObservationTests(unittest.TestCase):
 def test_in_progress_sensor_summary_is_not_available_in_replay(self):
  w={'start_utc':'2015-01-01T12:00:00+00:00','end_utc':'2015-01-01T13:00:00+00:00','date':'2015-01-01','duration_min':60,'workout_id':'ride','source':'imported'}
  self.assertEqual(analyze([w],as_of='2015-01-01T12:30:00+00:00')['workouts'],[])
  self.assertEqual(len(analyze([w],as_of=w['end_utc'])['workouts']),1)
 def test_overlapping_ride_does_not_enter_prior_reference(self):
  w={'start_utc':'2015-01-01T12:00:00+00:00','end_utc':'2015-01-01T14:00:00+00:00','date':'2015-01-01','duration_min':120,'workout_id':'early','hr_mean':150}
  target={**w,'start_utc':'2015-01-01T13:00:00+00:00','end_utc':'2015-01-01T15:00:00+00:00','workout_id':'target'}
  a=analyze([w,target]);self.assertEqual(a['workouts'][1]['relative_analysis']['baseline_sessions'],0)

 def test_current_manual_ride_does_not_compare_with_decade_old_hr(self):
  rows=[{'start_utc':'2015-01-01T12:00:00+00:00','date':'2015-01-01','duration_min':30,'workout_id':'old','hr_mean':150},
        {'start_utc':'2026-10-21T12:00:00+00:00','date':'2026-10-21','duration_min':30,'workout_id':'new','hr_mean':170,'source':'manual'}]
  a=analyze(rows,now=datetime(2026,10,21,14,tzinfo=timezone.utc))
  self.assertEqual(a['workouts'][-1]['relative_analysis']['baseline_sessions'],0)
  self.assertIsNone(a['workouts'][-1]['relative_analysis']['hr_delta_bpm'])
