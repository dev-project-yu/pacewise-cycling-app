"""Goal evaluation uses actual sampled HR zone minutes, not summary means."""
import unittest
from app import physiology as ph
from test_physiology import ride,PARAMS

def row(day=0,hr=125,minutes=30,segments=None):
 w,s=ride(day,hr,minutes,segments);w['physiology']=ph.session(w,s,PARAMS);return w

class GoalEvaluationTests(unittest.TestCase):
 def test_pooled_minutes_not_mean_of_percentages(self):
  records=[row(1,125,10),row(0,164,90)]
  e=ph.intensity_evaluation(records,PARAMS)['recent_five']
  self.assertAlmostEqual(e['zones'][2]['percent'],10)
  self.assertAlmostEqual(e['zones'][3]['percent'],90)
  self.assertEqual(e['status'],'insufficient_data')
 def test_latest_and_five_can_disagree(self):
  records=[row(4,164),row(3,164),row(2,164),row(1,164),row(0,125)]
  e=ph.intensity_evaluation(records,PARAMS)
  self.assertEqual(e['latest']['status'],'matches_goal')
  self.assertEqual(e['recent_five']['status'],'deviates_goal')
  r=ph.recommendation(records,{'ratio':1},PARAMS,e)
  self.assertEqual(r['evaluation_scope'],'latest_and_recent');self.assertEqual(r['reason'],'latest_improved')
  self.assertTrue(r['latest_improved']);self.assertEqual(r['target_hrr'],[.4,.6])
 def test_same_mean_hr_different_distribution(self):
  # Both mean HRR .5; one steady moderate and one alternating low/high.
  a=row(0,125,30)
  b=row(0,segments=[86 if i%2==0 else 164 for i in range(31)])
  ea=ph.intensity_evaluation([a],PARAMS)['latest'];eb=ph.intensity_evaluation([b],PARAMS)['latest']
  self.assertAlmostEqual(a['physiology']['mean_hrr'],b['physiology']['mean_hrr'])
  self.assertNotEqual(ea['focus_percent'],eb['focus_percent'])
  self.assertEqual(ea['status'],'matches_goal');self.assertEqual(eb['status'],'deviates_goal')
 def test_thresholds_and_goal_change(self):
  w=row(0,125)
  self.assertEqual(ph.intensity_evaluation([w],PARAMS)['latest']['status'],'matches_goal')
  easy=ph.intensity_evaluation([w],dict(PARAMS,goal='easy'))['latest']
  self.assertEqual(easy['status'],'deviates_goal');self.assertEqual(easy['direction'],'above_target')
  self.assertEqual(easy['thresholds']['minimum_focus_pct'],80)
 def test_fewer_than_three_and_missing_trace(self):
  self.assertEqual(ph.intensity_evaluation([row(0),row(1)],PARAMS)['recent_five']['status'],'insufficient_data')
  bad=row(0);bad['physiology']=ph.session(bad,None,PARAMS)
  records=[row(i) for i in range(1,7)]+[bad]
  e=ph.intensity_evaluation(records,PARAMS)
  self.assertEqual(e['latest']['status'],'insufficient_data')
  self.assertEqual(e['recent_five']['evaluated_sessions'],4)
  self.assertEqual(e['recent_five']['status'],'insufficient_data')
  self.assertTrue(e['recent_five']['partial_distribution'])
  self.assertEqual(ph.recommendation(records,{'ratio':1},PARAMS,e)['action'],'unavailable')
 def test_missing_parameters_do_not_become_zero_distribution(self):
  p=dict(PARAMS,hr_rest=None);w=row(0);w['physiology']=ph.session(w,None,p)
  e=ph.intensity_evaluation([w],p)['latest']
  self.assertIsNone(e['zones']);self.assertIsNone(e['focus_percent']);self.assertEqual(e['status'],'insufficient_data')
 def test_latest_five_does_not_substitute_older_good_rides(self):
  records=[row(i) for i in range(6)]
  records[0]['physiology']=ph.unavailable('missing_hr_series')
  e=ph.intensity_evaluation(records,PARAMS)['recent_five']
  self.assertEqual(e['selected_sessions'],5);self.assertEqual(e['evaluated_sessions'],4)
 def test_matched_distribution_different_load_changes_advice(self):
  records=[row(i) for i in range(5)]
  stable=ph.recommendation(records,{'ratio':.98},PARAMS)
  elevated=ph.recommendation(records,{'ratio':1.68},PARAMS)
  self.assertEqual(stable['reason'],'maintain');self.assertEqual(elevated['reason'],'hold_intensity')
  self.assertEqual(stable['target_hrr'],elevated['target_hrr'])
  self.assertNotEqual(stable['message'],elevated['message'])
 def test_below_goal_not_increased_when_load_high(self):
  records=[row(i,100) for i in range(5)]
  normal=ph.recommendation(records,{'ratio':1},PARAMS)
  high=ph.recommendation(records,{'ratio':1.5},PARAMS)
  self.assertEqual(normal['reason'],'gradual_goal');self.assertEqual(normal['action'],'review')
  self.assertEqual(high['reason'],'do_not_raise');self.assertEqual(high['action'],'hold');self.assertIsNone(high['target_hrr'])
 def test_partial_load_reference_still_reports_single_ride_evidence(self):
  r=ph.recommendation([row(0)],{'ratio':None},PARAMS)
  self.assertEqual(r['reason'],'maintain_limited_load');self.assertFalse(r['load_reference_available'])
  self.assertEqual(r['recent_evaluation'],'insufficient_data');self.assertIsNotNone(r['evaluation_message'])
