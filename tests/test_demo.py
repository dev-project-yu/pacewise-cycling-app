import unittest,json,sqlite3
from fastapi.testclient import TestClient
from app.main import app,ROOT
class DemoTests(unittest.TestCase):
 def test_five_real_anonymous_profiles_and_history(self):
  with TestClient(app) as c:
   users=c.get('/api/demo/users').json()['items'];self.assertEqual(len(users),5)
   self.assertEqual([u['label'] for u in users],['Rider '+x for x in 'ABCDE'])
   signatures=[]
   for u in users:
    d=c.get('/api/demo/users/'+u['user_id']).json();w=d['workouts'];r=d['report']
    self.assertEqual(len(w),u['workouts']);self.assertFalse(d['read_only']);self.assertEqual(d['anchor_date'],u['end'])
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
