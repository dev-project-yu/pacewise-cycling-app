import unittest
from datetime import datetime,date,timezone
from scripts.shift_cycling_database import transform
from app.profile_analysis import analyze

def ride(start,end):
 p={'date':start[:10],'start_utc':start,'end_utc':end,'source':'imported','workout_id':'example','duration_min':30,'distance_km':12,'avg_speed_kmh':24}
 s={'timestamp':[datetime.fromisoformat(start).timestamp(),datetime.fromisoformat(end).timestamp()],'heart_rate':[140,150],'speed':[23,25],'altitude':[0,5]}
 return p,s
class DateShiftTests(unittest.TestCase):
 def test_script_calendar_year_rule_and_measurements(self):
  p,s=ride('2015-07-06T10:00:00+00:00','2015-07-06T10:30:00+00:00');r,e=transform(p,s,11,date(2026,10,22));self.assertIsNone(e)
  self.assertEqual(r['payload']['date'],'2026-07-06');self.assertEqual(r['series']['timestamp'][1]-r['series']['timestamp'][0],1800)
  for key in ['heart_rate','speed','altitude']:self.assertEqual(s[key],r['series'][key])
  for key in ['duration_min','distance_km','avg_speed_kmh']:self.assertEqual(p[key],r['payload'][key])
  self.assertEqual(p['date'],'2015-07-06')
 def test_latest_year_does_not_align_month_and_day(self):
  p,s=ride('2016-01-01T10:00:00+00:00','2016-01-01T10:30:00+00:00');r,e=transform(p,s,10,date(2026,10,22));self.assertEqual(r['payload']['date'],'2026-01-01')
 def test_future_start_is_quarantined(self):
  p,s=ride('2015-12-30T10:00:00+00:00','2015-12-30T10:30:00+00:00');self.assertEqual(transform(p,s,11,date(2026,10,22))[1],'future_start_date')
 def test_future_last_point_quarantines_whole_ride(self):
  p,s=ride('2015-10-22T23:30:00+00:00','2015-10-23T00:00:00+00:00');self.assertEqual(transform(p,s,11,date(2026,10,22))[1],'future_raw_timestamp')
 def test_invalid_leap_date_is_quarantined(self):
  p,s=ride('2016-02-29T10:00:00+00:00','2016-02-29T10:30:00+00:00');self.assertEqual(transform(p,s,10,date(2026,10,22))[1],'invalid_calendar_date')
 def test_cannot_shift_twice(self):
  p,s=ride('2015-07-06T10:00:00+00:00','2015-07-06T10:30:00+00:00');r,e=transform(p,s,11,date(2026,10,22))
  with self.assertRaises(ValueError):transform(r['payload'],r['series'],11,date(2026,10,22))
 def test_tomorrow_demo_ride_is_hidden_until_completed(self):
  p,s=ride('2015-10-22T10:00:00+00:00','2015-10-22T10:30:00+00:00');r,e=transform(p,s,11,date(2026,10,22));now=datetime(2026,10,21,12,tzinfo=timezone.utc)
  a=analyze([r['payload']],now=now);self.assertEqual(a['workouts'],[]);self.assertEqual(a['excluded_future_count'],1)
  p2,s2=ride('2015-10-20T10:00:00+00:00','2015-10-20T10:30:00+00:00');r2,e=transform(p2,s2,11,date(2026,10,22))
  a=analyze([r2['payload'],r['payload']],now=now);self.assertEqual(len(a['workouts']),1)
