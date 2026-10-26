import unittest
from test_physiology import ride, NOW, PARAMS
from app import physiology as ph

class AutoLoadTests(unittest.TestCase):
 def rows(self, days):
  rows=[]
  for day in days:
   w,s=ride(day);w['physiology']=ph.session(w,s,PARAMS);rows.append(w)
  return rows
 def test_legacy_log_inputs_do_not_affect_load(self):
  rows=self.rows([0,6,20,40])
  a=ph.training_load(rows,NOW,PARAMS)
  b=ph.training_load(rows,NOW,{**PARAMS,'log_complete':False,'history_start':None})
  self.assertEqual(a,b);self.assertIsNotNone(b['ratio'])
 def test_empty_days_are_zero_added_load(self):
  r=ph.training_load(self.rows([0,6,20,40]),NOW,PARAMS)
  self.assertEqual(sum(d['trimp']==0 for d in r['daily']),25)
  self.assertAlmostEqual(r['week']['daily_average'],r['week']['known_trimp']/7)
 def test_bad_record_is_missing_not_zero(self):
  rows=self.rows([0,6,20,40]);rows[0]['physiology']=ph.unavailable('missing_hr')
  r=ph.training_load(rows,NOW,PARAMS)
  self.assertIsNone(r['daily'][-1]['trimp']);self.assertIsNone(r['week']['daily_average'])
  self.assertIsNone(r['ratio']);self.assertEqual(r['reason'],'incomplete_ride_data')
  self.assertEqual(r['month']['incomplete_count'],1)
 def test_short_span_has_no_ratio(self):
  r=ph.training_load(self.rows([0,4,8]),NOW,PARAMS)
  self.assertEqual(r['status'],'estimated');self.assertIsNone(r['ratio'])
  self.assertIsNotNone(r['month']['daily_average']);self.assertFalse(r['baseline_sufficient'])
 def test_sparse_long_span_has_no_ratio(self):
  r=ph.training_load(self.rows([0,40]),NOW,PARAMS)
  self.assertIsNone(r['ratio']);self.assertEqual(r['reason'],'insufficient_baseline')
 def test_future_records_do_not_extend_baseline(self):
  r=ph.training_load(self.rows([-1,0,4,8]),NOW,PARAMS)
  self.assertEqual(r['month']['count'],3);self.assertEqual(r['observed_span_days'],9)
