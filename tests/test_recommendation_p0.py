"""Behavioral boundaries for conservative advice; no efficacy claims."""
import unittest
from datetime import timedelta
from app import physiology as ph
from test_physiology import PARAMS, NOW, ride
from test_goal_evaluation import row

class RecommendationP0Tests(unittest.TestCase):
 def history(self, hr=160, growth=True):
  return [row(i,hr,60 if growth and i<=7 else 30) for i in range(29)]
 def test_optional_light_requires_joint_evidence(self):
  for growth in [False,True]:
   r=ph.recommendation(self.history(growth=growth),{'ratio':1.31},PARAMS)
   self.assertEqual(r['reason'],'consider_easier' if growth else 'above_goal')
   if growth:
    self.assertEqual(r['target_kind'],'optional_light');self.assertIn('rest',r['conservative_options'])
  for ratio in [1.22,1.3,None]:
   r=ph.recommendation(self.history(),{'ratio':ratio},PARAMS)
   self.assertEqual(r['reason'],'above_goal');self.assertEqual(r['target_hrr'],[.4,.6])
 def test_frequency_and_days_without_duration_growth(self):
  rows=[row(i,160,15 if i<=7 else 30) for i in range(29) if i<=7 or i%2==0]
  r=ph.recommendation(rows,{'ratio':1.5},PARAMS)
  c=r['activity_context'];self.assertTrue(c['comparison_available'])
  self.assertIn('active_days',c['increased_dimensions']);self.assertIn('count',c['increased_dimensions'])
  self.assertNotIn('minutes',c['increased_dimensions']);self.assertEqual(r['reason'],'consider_easier')
 def test_latest_improvement_not_overridden_even_with_growth(self):
  rows=self.history();rows[0]=row(0,125)
  r=ph.recommendation(rows,{'ratio':1.68},PARAMS)
  self.assertEqual(r['reason'],'latest_improved');self.assertEqual(r['target_hrr'],[.4,.6])
  self.assertEqual(r['latest_evaluation'],'matches_goal');self.assertEqual(r['recent_evaluation'],'deviates_goal')
  self.assertIn('rest',r['conservative_options'])
 def test_matching_high_load_keeps_conservative_choices(self):
  r=ph.recommendation(self.history(hr=125),{'ratio':1.68},PARAMS)
  self.assertEqual(r['reason'],'hold_intensity');self.assertIn('shorter_ride',r['conservative_options'])
  self.assertIn('frequency',r['message']['key']);self.assertNotIn('duration_minutes',r)
 def test_missing_coefficients_preserve_real_hrr_evaluation(self):
  p=dict(PARAMS,trimp_model=None);w,s=ride(0);w['physiology']=ph.session(w,s,p)
  e=ph.intensity_evaluation([w],p);self.assertEqual(e['latest']['status'],'matches_goal')
  r=ph.recommendation([w],ph.training_load([w],NOW,p),p,e)
  self.assertEqual(r['load_state'],'insufficient_data');self.assertEqual(r['target_hrr'],[.4,.6])
  self.assertTrue(any('unknown' in s for s in r['limitations']))
 def test_shortfall_is_not_synonym_for_low_intensity(self):
  # 50% moderate + 20% vigorous + 30% light: below minimum focus,
  # without exceeding the health goal's allowed high-share cutoff.
  w=row();w['physiology']['zones']=[dict(z,minutes=30*p/100,percent=p) for z,p in zip(w['physiology']['zones'],[0,30,50,20,0])]
  p=dict(PARAMS,goal='endurance');e=ph.intensity_evaluation([w],p)['latest']
  self.assertEqual(e['direction'],'target_time_shortfall');self.assertFalse(e['entirely_below_target'])
  self.assertEqual(ph.recommendation([w],{'ratio':1},p)['reason'],'review_distribution')
  self.assertTrue(ph.intensity_evaluation([row(0,100)],p)['latest']['entirely_below_target'])
 def test_old_recent_five_do_not_establish_current_light_need(self):
  rows=[row(i,160) for i in [0,31,32,33,34,60]]
  r=ph.recommendation(rows,{'ratio':1.7},PARAMS)
  self.assertFalse(r['recent_relevant_to_load_window']);self.assertEqual(r['reason'],'above_goal')
 def test_current_partial_day_does_not_distort_complete_week_comparison(self):
  rows=self.history();before=ph.activity_context(rows,NOW)
  rows.append(row(0,160,240));after=ph.activity_context(rows,NOW)
  self.assertEqual(before['complete_week'],after['complete_week'])
  self.assertEqual(after['recent_window']['count'],before['recent_window']['count']+1)
 def test_three_same_day_rides_are_not_three_training_days(self):
  rows=[row(0),row(0),row(0),row(40)]
  l=ph.training_load(rows,NOW,PARAMS)
  self.assertIsNone(l['ratio']);self.assertEqual(l['evaluated_days_28'],1)
 def test_no_earlier_window_or_invalid_old_row_cannot_qualify_baseline(self):
  for rows in [[row(i) for i in [0,1,2,40]],[row(i) for i in [0,6,20,40]]]:
   if rows[2]['start_utc']==row(20)['start_utc']:rows[-1]['physiology']=ph.unavailable('missing_hr')
   l=ph.training_load(rows,NOW,PARAMS);self.assertIsNone(l['ratio'])
 def test_goal_allocation_boundaries_remain_policy_only(self):
  p=dict(PARAMS,goal='endurance')
  for shares,direction in [([0,40,60,0,0],'within_target'),([0,40.01,59.99,0,0],'target_time_shortfall'),([0,20,60,20,0],'within_target'),([0,19.99,60,20.01,0],'above_target'),([0,20,60,15,5],'within_target'),([0,20,60,14.999,5.001],'above_target')]:
   w=row();w['physiology']['zones']=[dict(z,minutes=30*v/100,percent=v) for z,v in zip(w['physiology']['zones'],shares)]
   e=ph.intensity_evaluation([w],p)['latest']
   self.assertEqual(e['direction'],direction);self.assertTrue(e['allocation_rules_are_project_policy'])
