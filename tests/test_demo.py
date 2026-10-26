import unittest,json,sqlite3,tempfile
from pathlib import Path
from datetime import datetime,timezone,timedelta
from app import main
from app.profile_analysis import instant,observed_at
from fastapi.testclient import TestClient
from app.main import app,ROOT
class DemoTests(unittest.TestCase):
 def setUp(self):
  # Every test starts from the shipped seed; never depend on or edit personal DB.
  self.directory=tempfile.TemporaryDirectory()
  self.original_db=main.DB_PATH
  main.DB_PATH=Path(self.directory.name)/'demo.sqlite'
  self.addCleanup(self.directory.cleanup)
  self.addCleanup(setattr,main,'DB_PATH',self.original_db)

 def test_five_real_anonymous_profiles_and_history(self):
  with TestClient(app) as c:
   users=c.get('/api/demo/users').json()['items'];self.assertEqual(len(users),5)
   self.assertEqual([u['label'] for u in users],['Rider '+x for x in 'ABCDE'])
   signatures=[]
   for u in users:
    d=c.get('/api/demo/users/'+u['user_id']).json();w=d['workouts'];r=d['report']
    self.assertEqual(len(w),u['workouts']);self.assertFalse(d['read_only']);self.assertEqual(d['anchor_date'],instant(d['analysis']['cutoff_utc']).date().isoformat())
    self.assertEqual(d['analysis']['mode'],'demo')
    self.assertEqual(instant(d['analysis']['cutoff_utc']),max(observed_at(x) for x in w))
    self.assertEqual(u['end'],max(x['date'] for x in w))
    self.assertEqual(d['analysis']['demo_dates_are_simulated'],bool(json.loads((ROOT/'data/cycling_seed.json').read_text()).get('demo_date_shift')));self.assertEqual(d['summary']['weekly_minutes'],r['volume']['week']['minutes'])
    self.assertEqual([g['month'] for g in d['months']],sorted({x['date'][:7] for x in w},reverse=True))
    self.assertTrue(all(x['activity']=='cycling' for x in w));self.assertGreaterEqual(len(w),5)
    signatures.append((r['baseline']['metrics']['duration_min']['median'],r['volume']['week']['minutes']))
   self.assertEqual(len(set(signatures)),5)
 def test_privacy_and_real_sensor_dates(self):
  seed=json.loads((ROOT/'data/cycling_seed.json').read_text())
  with TestClient(app) as c:
   for profile in seed['profiles']:
    response=c.get('/api/demo/users/'+profile['profile_key']);d=response.json()
    self.assertNotIn('route_key',response.text);self.assertNotIn('source_user_id',response.text)
    self.assertNotIn('latitude',response.text);self.assertNotIn('longitude',response.text)
    raw=profile['workouts'][0];p=raw['payload'];s=c.get('/api/demo/workouts/'+p['workout_id']+'/sensor').json()['series']
    self.assertEqual(s,raw['series']);self.assertNotIn('latitude',s);self.assertNotIn('longitude',s)
    from datetime import datetime
    self.assertEqual(datetime.fromisoformat(p['start_utc']).timestamp(),s['timestamp'][0])
    self.assertEqual(datetime.fromisoformat(p['end_utc']).timestamp(),s['timestamp'][-1])
    self.assertTrue(all(a<b for a,b in zip(s['timestamp'],s['timestamp'][1:])))
    csv=c.get('/api/export',params={'profile_id':profile['profile_key']});self.assertEqual(csv.status_code,200)
    self.assertNotIn('latitude',csv.text);self.assertNotIn('source_user_id',csv.text)
 def test_unknown_and_unrelated_users(self):
  with TestClient(app) as c:
   before=c.get('/api/workouts').json()
   self.assertEqual(c.get('/api/demo/users/not-a-rider').status_code,404)
   self.assertEqual(c.get('/api/demo/workouts/missing/sensor').status_code,404)
   c.get('/api/demo/users/rider-a');self.assertEqual(c.get('/api/workouts').json(),before)

 def test_manual_record_uses_live_cutoff_and_explicit_replay_remains_historical(self):
  with TestClient(app) as c:
   key='rider-a';url='/api/demo/users/'+key
   original=c.get(url).json();historical=original['analysis']['cutoff_utc']
   occurred=datetime.now(timezone.utc)-timedelta(minutes=1)
   response=c.post(url+'/workouts',json={'start_utc':occurred.isoformat(),'duration_min':30})
   self.assertEqual(response.status_code,201)
   before=datetime.now(timezone.utc);live=c.get(url).json();after=datetime.now(timezone.utc)
   self.assertEqual(live['analysis']['mode'],'live')
   self.assertLessEqual(before,instant(live['analysis']['cutoff_utc']))
   self.assertLessEqual(instant(live['analysis']['cutoff_utc']),after)
   self.assertEqual(live['anchor_date'],instant(live['analysis']['cutoff_utc']).date().isoformat())
   self.assertTrue(any(w['source']=='manual' for w in live['workouts']))
   users=c.get('/api/demo/users').json()['items'];user=next(x for x in users if x['user_id']==key)
   self.assertEqual(user['end'],max(w['date'] for w in live['workouts']))
   replay=c.get(url,params={'as_of':historical}).json()
   self.assertEqual(replay['analysis']['mode'],'replay')
   self.assertEqual(replay['analysis']['cutoff_utc'],historical)
   self.assertEqual([w['workout_id'] for w in replay['workouts']],[w['workout_id'] for w in original['workouts']])
   self.assertEqual(replay['analysis']['excluded_future_count'],1)
