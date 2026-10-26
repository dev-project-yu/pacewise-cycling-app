"""Actual seed HR + explicitly fictional calibration: demo readiness regression."""
import json, math, sqlite3, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from app import main
from app.demo_physiology import initialize_demo_parameters

class DemoPhysiologyTests(unittest.TestCase):
 def setUp(self):
  self.old=main.DB_PATH;self.temp=tempfile.TemporaryDirectory();main.DB_PATH=Path(self.temp.name)/'demo.db'
  self.client=TestClient(main.app);self.client.__enter__()
 def tearDown(self):
  self.client.__exit__(None,None,None);main.DB_PATH=self.old;self.temp.cleanup()
 def test_five_actual_profiles_have_computable_results(self):
  from scripts.import_cycling import CANDIDATES
  seed=json.loads((main.ROOT/'data/cycling_seed.json').read_text())
  self.assertEqual({key:(label,uid) for key,label,uid in CANDIDATES},
                   {p['profile_key']:(p['label'],str(p['source_user_id'])) for p in seed['profiles']})
  actions=[]
  for key in ['rider-a','rider-b','rider-c','rider-d','rider-e']:
   d=self.client.get('/api/demo/users/'+key).json();p=d['report']['physiology'];load=p['load'];r=p['recommendation']
   self.assertTrue(p['parameters']['is_simulated']);self.assertEqual(p['parameters']['hr_max_source'],'simulated')
   self.assertEqual(load['record_scope'],'selected_demo_records');self.assertFalse(load['log_complete_confirmed']);self.assertFalse(load['log_complete_assumed']);self.assertTrue(load['zero_unrecorded_days'])
   
   if load['baseline_sufficient']:
    self.assertTrue(math.isfinite(load['ratio']));self.assertGreater(load['ratio'],0);self.assertLessEqual(load['ratio'],4.000001)
   else:
    self.assertIsNone(load['ratio']);self.assertEqual(load['status'],'estimated')
   self.assertIsNotNone(r['target_hrr']);self.assertNotEqual(r['action'],'unavailable');actions.append(r['reason'])
   for w in d['workouts']:
    a=w['physiology'];self.assertTrue(a['is_simulated']);self.assertEqual(a['status'],'ok')
    self.assertGreater(a['trimp'],0);self.assertTrue(math.isfinite(a['trimp']))
    self.assertAlmostEqual(sum(z['percent'] for z in a['zones']),100)
    self.assertAlmostEqual(sum(z['minutes'] for z in a['zones']),a['evaluated_minutes'])
   # Recompute displayed 7/28 sums from the very same API rides.
   for k in ['week','month']:
    start=load[k]['start_utc'];total=sum(w['physiology']['trimp'] for w in d['workouts'] if w['start_utc']>=start)
    self.assertAlmostEqual(load[k]['daily_average'],total/load[k]['days'])
  self.assertGreaterEqual(len(set(actions)),3)
 def test_personal_empty_settings_not_fabricated(self):
  p=self.client.get('/api/profiles/mine/physiology').json()
  self.assertIsNone(p['hr_max']);self.assertFalse(p['is_simulated'])
 def test_demo_parameters_do_not_replace_user_edits(self):
  p=self.client.get('/api/profiles/rider-a/physiology').json();p.pop('simulation_note',None);p['hr_max']=198
  self.assertEqual(self.client.post('/api/profiles/rider-a/physiology',json=p).status_code,200)
  with main.db() as c:initialize_demo_parameters(c);initialize_demo_parameters(c)
  self.assertEqual(self.client.get('/api/profiles/rider-a/physiology').json()['hr_max'],198)
 def test_simulated_source_cannot_hide_label(self):
  p=self.client.get('/api/profiles/rider-a/physiology').json();p.pop('simulation_note',None);p['is_simulated']=False
  self.assertEqual(self.client.post('/api/profiles/rider-a/physiology',json=p).status_code,422)
 def test_sparse_reference_and_beginner_advice(self):
  d=self.client.get('/api/demo/users/rider-d').json()['report']['physiology']
  self.assertTrue(d['load']['limited_samples']);self.assertEqual(d['recommendation']['reason'],'above_goal')
  self.assertEqual(d['recommendation']['target_hrr'],[.4,.6])
 def test_no_seed_or_sensor_rewriting(self):
  seed=json.loads((main.ROOT/'data/cycling_seed.json').read_text())
  with main.db() as c:
   for p in seed['profiles']:
    for w in p['workouts']:
     r=c.execute('SELECT payload_json,sensor_json FROM cycling_workouts WHERE profile_key=? AND source_workout_id=?',(p['profile_key'],w['source_workout_id'])).fetchone()
     self.assertEqual(json.loads(r[0]),w['payload']);self.assertEqual(json.loads(r[1]),w['series'])

 def test_manual_hr_not_mislabeled_endomondo(self):
  from app import physiology as ph
  params=self.client.get('/api/profiles/rider-a/physiology').json()
  p=ph.session({'duration_min':30,'hr_mean':120},None,params)
  self.assertEqual(p['heart_rate_source'],'manual_reported_mean');self.assertTrue(p['is_simulated'])
  self.assertIsNone(p['zones']);self.assertIsNotNone(p['trimp'])

 def test_goal_evaluation_for_actual_demo_rides(self):
  expected={'rider-a':'deviates_goal','rider-b':'matches_goal','rider-c':'deviates_goal','rider-d':'deviates_goal','rider-e':'matches_goal'}
  for key,status in expected.items():
   p=self.client.get('/api/demo/users/'+key).json()['report']['physiology']
   self.assertEqual(p['intensity_evaluation']['latest']['status'],status)
   self.assertEqual(p['intensity_evaluation']['recent_five']['status'],status)
   self.assertEqual(p['intensity_evaluation']['recent_five']['selected_sessions'],5)
   self.assertIsNotNone(p['recommendation']['evaluation_message'])
