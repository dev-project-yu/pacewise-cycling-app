import unittest
from math import nextafter, inf
from app import physiology as ph
from test_goal_evaluation import row
from test_physiology import PARAMS, NOW

class LoadPolicyTests(unittest.TestCase):
 def test_ratio_band_boundaries(self):
  for value,status in [(None,'insufficient_data'),(0,'decreased'),(.799,'decreased'),(.8,'maintaining'),(1,'maintaining'),(1.000001,'progressive'),(1.22,'progressive'),(1.3,'progressive'),(1.300001,'increased')]:
   self.assertEqual(ph.load_state(value),status)
 def test_boundary_arithmetic_noise_uses_equality_band(self):
  for boundary,equality in [(.8,'maintaining'),(1.,'maintaining'),(1.3,'progressive')]:
   for value in [boundary,nextafter(boundary,-inf),nextafter(boundary,inf),boundary-1e-13,boundary+1e-13]:
    with self.subTest(boundary=boundary,value=value):
     self.assertEqual(ph.load_state(value),equality)
 def test_real_boundary_differences_are_not_rounded_away(self):
  for boundary,below,above in [(.8,'decreased','maintaining'),(1.,'maintaining','progressive'),(1.3,'progressive','increased')]:
   for difference in [1e-10,1e-9,1e-6,.00001]:
    with self.subTest(boundary=boundary,difference=difference):
     self.assertEqual(ph.load_state(boundary-difference),below)
     self.assertEqual(ph.load_state(boundary+difference),above)
 def test_constant_daily_load_retains_raw_ratio_and_maintaining_state(self):
  rides=[row(i) for i in range(29)]
  load=ph.training_load(rides,NOW,PARAMS)
  self.assertEqual(load['ratio'],load['week']['daily_average']/load['month']['daily_average'])
  self.assertAlmostEqual(load['ratio'],1.,places=14)
  self.assertEqual(load['load_state'],'maintaining')
  self.assertEqual(ph.recommendation(rides,load,PARAMS)['load_state'],'maintaining')
 def test_old_122_rule_removed(self):
  r=ph.recommendation([row(i,160) for i in range(5)],{'ratio':1.224728},dict(PARAMS,goal='endurance'))
  self.assertEqual(r['reason'],'above_goal');self.assertEqual(r['target_hrr'],[.4,.6])
  self.assertEqual(r['load_state'],'progressive')
 def test_high_ratio_alone_does_not_prescribe_light(self):
  r=ph.recommendation([row(i,160) for i in range(5)],{'ratio':1.31},PARAMS)
  self.assertEqual(r['reason'],'above_goal');self.assertEqual(r['target_hrr'],[.4,.6])
 def test_beginner_alone_no_longer_forces_light(self):
  r=ph.recommendation([row(i,160) for i in range(5)],{'ratio':1.22},dict(PARAMS,experience='beginner'))
  self.assertEqual(r['target_hrr'],[.4,.6]);self.assertEqual(r['reason'],'above_goal')
 def test_matching_intensity_retained_at_progressive_and_marked_load(self):
  for ratio in [.7,.98,1.22,1.31]:
   r=ph.recommendation([row(i) for i in range(5)],{'ratio':ratio},PARAMS)
   self.assertEqual(r['target_hrr'],[.4,.6]);self.assertEqual(r['reason'],'hold_intensity' if ratio>1.3 else 'maintain')
 def test_low_intensity_does_not_add_duration(self):
  r=ph.recommendation([row(i,100) for i in range(5)],{'ratio':1.22},PARAMS)
  self.assertEqual(r['reason'],'gradual_goal');self.assertEqual(r['target_hrr'],[.4,.6]);self.assertNotIn('duration',r)
 def test_missing_latest_never_gets_precise_target(self):
  w=row(0);w['physiology']=ph.unavailable('missing_hr_series')
  r=ph.recommendation([row(i) for i in range(1,5)]+[w],{'ratio':1.4},PARAMS)
  self.assertIsNone(r['target_hrr']);self.assertEqual(r['action'],'unavailable')
