"""Synthetic unit fixtures exercise quality gates; demo data remain entirely real."""
import copy,unittest
from datetime import datetime,timezone
from app.cycling_quality import process_ride
NOW=datetime(2026,10,21,tzinfo=timezone.utc)
def raw():
 n=61;base=datetime(2015,1,1,tzinfo=timezone.utc).timestamp()
 return {'timestamp':[base+10*i for i in range(n)],'heart_rate':[140+i%8 for i in range(n)],'speed':[20+i%3 for i in range(n)],'latitude':[37+i*.0003 for i in range(n)],'longitude':[127+i*.0003 for i in range(n)],'altitude':[100+i%4 for i in range(n)]}
def result(r):return process_ride(r,'opaque',NOW)
class QualityTests(unittest.TestCase):
 def test_native_time_weighted_distance_and_sources(self):
  ride,error=result(raw());self.assertIsNone(error);p=ride['payload']
  self.assertEqual(p['duration_min'],10);self.assertEqual(p['elapsed_duration_min'],10)
  self.assertEqual(p['moving_duration_min'],10);self.assertEqual(p['speed_source'],'recorded_speed')
  self.assertAlmostEqual(p['distance_km'],p['avg_speed_kmh']/6)
  self.assertNotIn('latitude',ride['series']);self.assertEqual(ride['series']['altitude'][0],0)
 def test_missing_speed_uses_qualified_gps(self):
  r=raw();r.pop('speed');p=result(r)[0]['payload']
  self.assertEqual(p['speed_source'],'gps_derived');self.assertEqual(p['speed_confidence'],'approximate');self.assertGreater(p['distance_km'],0)
 def test_missing_speed_and_gps_never_become_zero_distance(self):
  r=raw();r.pop('speed');r['latitude']=[0]*61;r['longitude']=[0]*61
  p=result(r)[0]['payload'];self.assertIsNone(p['distance_km']);self.assertIsNone(p['avg_speed_kmh']);self.assertIsNone(p['moving_duration_min'])
 def test_reversed_and_duplicate_time_quarantined(self):
  for value in [0,-1]:
   r=raw();r['timestamp'][3]=r['timestamp'][2]+value;self.assertEqual(result(r)[1],'non_increasing_timestamp')
 def test_gaps_and_abnormal_span_quarantined(self):
  r=raw();r['timestamp'][30:]=[t+400 for t in r['timestamp'][30:]];self.assertEqual(result(r)[1],'time_gaps')
  r=raw();r['timestamp'][-1]+=86400;self.assertEqual(result(r)[1],'abnormal_span')
 def test_flat_invalid_and_misaligned_hr_quarantined(self):
  for values in [[0]*61,[150]*61,[140,150]]:
   r=raw();r['heart_rate']=values;self.assertIn(result(r)[1],['flat_heart_rate','insufficient_heart_rate'])
 def test_future_time_quarantined(self):
  r=raw();r['timestamp']=[NOW.timestamp()+i*10 for i in range(61)];self.assertEqual(result(r)[1],'timestamp_outside_observed_past')
 def test_gps_jump_does_not_create_fake_distance(self):
  r=raw();r.pop('speed');r['latitude'][20]=60
  p=result(r)[0]['payload'];self.assertEqual(p['quality']['gps_jump_segments'],2);self.assertLess(p['distance_km'],10);self.assertIsNone(p['route_key'])
 def test_flat_altitude_not_claimed_as_zero_climb(self):
  r=raw();r['altitude']=[0]*61;p=result(r)[0]['payload'];self.assertIsNone(p['altitude_gain_m'])
 def test_gaps_are_excluded_from_effective_time(self):
  r=raw();r['timestamp'][30:]=[t+51 for t in r['timestamp'][30:]]
  ride,error=result(r);self.assertIsNone(error)
  self.assertAlmostEqual(ride['payload']['effective_duration_min'],590/60);self.assertAlmostEqual(ride['payload']['elapsed_duration_min'],651/60)
