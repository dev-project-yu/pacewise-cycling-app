import copy
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from fastapi.testclient import TestClient
from app import main
from app.profile_analysis import analyze
from app.personal_report import build_report, CONFIG

NOW = datetime(2026, 10, 21, 12, tzinfo=timezone.utc)


def workout(day, *, speed=20, hr=150, duration=30, route='same-route', activity='cycling', source='imported'):
    stamp = NOW - timedelta(days=day)
    return {'workout_id':str(day), 'start_utc':stamp.isoformat(), 'date':stamp.date().isoformat(),
            'duration_min':duration, 'distance_km':duration * speed / 60 if speed else None,
            'avg_speed_kmh':speed, 'hr_mean':hr, 'route_key':route, 'speed_source':'recorded_speed',
            'activity':activity, 'source':source, 'intensity':'unknown'}


def report(rows, as_of=None):
    return build_report(analyze(rows, now=NOW, as_of=as_of), now=NOW)


class ReportTests(unittest.TestCase):
    def test_median_quartiles_missing_values_and_zero_are_not_fabricated(self):
        rows = [workout(i, duration=10 * (i + 1)) for i in range(5)]
        rows[0]['hr_mean'] = None
        rows[1]['hr_mean'] = 0
        rows[2]['hr_mean'] = 'nan'
        value = report(rows)['baseline']['metrics']
        self.assertEqual(value['duration_min'], {'count':5,'median':30,'q1':20,'q3':40})
        self.assertEqual(value['hr_mean']['count'], 2)

    def test_baseline_prefers_recent_same_activity_and_retains_missing_metrics(self):
        rows = [workout(i, source='manual') for i in range(7)]
        rows += [workout(120, hr=299), workout(3, hr=299, activity='unrelated')]
        result = report(rows)
        self.assertEqual(result['baseline']['count'], 7)
        self.assertEqual(result['baseline']['metrics']['hr_mean']['median'], 150)

    def test_recent_comparison_is_strictly_prior_and_metric_specific(self):
        rows = [workout(i, speed=24 if i<5 else 20,route=None) for i in range(12)]
        result = report(rows)
        p = result['performance']
        self.assertEqual(p['count'], 5)
        self.assertEqual(p['prior_count'], 7)
        self.assertAlmostEqual(p['metrics']['avg_speed_kmh']['change_pct'], 20)
        self.assertLess(p['reference_end'], p['target_start'])
        self.assertFalse(set(p['target_ids']) & set(p['reference_ids']))
        self.assertEqual(result['recommendation']['reason'], 'speed_outside_reference')

    def test_hr_match_respects_type_speed_duration_and_time(self):
        rows = [workout(i, hr=160 if i<2 else 150) for i in range(8)]
        rows += [workout(12, route='different-route', hr=299),workout(13,speed=10,hr=299),workout(14,duration=90,hr=299)]
        result = report(rows)
        pairs = result['heart_rate_speed']['matches']
        by_id = {w['workout_id']:w for w in rows}
        self.assertTrue(result['heart_rate_speed']['sufficient'])
        for p in pairs:
            for uid in p['reference_ids']:
                self.assertLess(by_id[uid]['start_utc'], p['target_utc'])
                self.assertNotIn(uid, ['12','13','14'])
        self.assertEqual(pairs[-1]['reference_hr'], 150)

    def test_replay_is_invariant_to_added_future_records(self):
        rows = [workout(i) for i in range(20)]
        cutoff = (NOW - timedelta(days=5)).isoformat()
        before = report(rows, cutoff)
        after = report(rows+[workout(-1,hr=299,duration=900)], cutoff)
        for key in ['baseline','performance','heart_rate_speed','volume','findings','recommendation']:
            self.assertEqual(before[key],after[key], key)

    def test_old_targets_do_not_create_current_hr_conclusions(self):
        rows = [workout(120+i) for i in range(10)] + [workout(0,speed=None,hr=None,source='manual')]
        result = report(rows)
        self.assertFalse(result['heart_rate_speed']['sufficient'])
        self.assertEqual(result['heart_rate_speed']['matches'], [])

    def test_zero_one_two_samples_no_forced_comparison(self):
        for count in range(3):
            result = report([workout(i) for i in range(count)])
            self.assertEqual(result['performance']['count'], 0)
            self.assertFalse(result['heart_rate_speed']['sufficient'])
            self.assertLessEqual(len(result['findings']), 3)
            if count:
                self.assertIsNotNone(result['single_session'])
                self.assertFalse(result['baseline']['historical_fallback'])
                self.assertEqual(result['recommendation']['reason'], 'small_sample')

    def test_stale_manual_reference_is_explicit(self):
        result = report([workout(120+i,source='manual') for i in range(8)])
        self.assertTrue(result['stale'])
        self.assertTrue(result['baseline']['historical_fallback'])
        self.assertEqual(result['recommendation']['reason'], 'stale_reference')

    def test_seven_day_boundary_and_28_day_windows(self):
        rows = [workout(i,source='manual') for i in range(60)]
        r = report(rows)
        self.assertEqual(r['volume']['week']['count'], 7)
        self.assertEqual(r['volume']['month']['count'], 28)
        self.assertEqual(r['volume']['prior_month']['count'], 28)
        self.assertEqual(len(r['volume']['prior_weeks']), 4)
        self.assertEqual(r['volume']['week_change_pct'], 0)
        self.assertEqual(r['baseline']['habits']['sessions_per_observed_week'],7)
        self.assertEqual(r['baseline']['habits']['median_gap_days'],1)

    def test_no_false_zero_baseline_volume_percent(self):
        r = report([workout(0),workout(40)])
        self.assertIsNone(r['volume']['week_change_pct'])

    def test_volume_increase_has_evidence_and_personal_target(self):
        rows = [workout(i,duration=60 if i<7 else 30) for i in range(40)]
        r = report(rows)
        self.assertEqual(r['recommendation']['reason'], 'volume_above_reference')
        self.assertEqual(r['recommendation']['message']['params']['typical'], 30)
        self.assertEqual(r['volume']['week_change_pct'], 100)

    def test_type_labels_do_not_define_physiological_intensity(self):
        rows = [workout(i,route=None) for i in range(12)]
        r = report(rows)
        self.assertEqual(r['recommendation']['reason'], 'repeat_reference')
        self.assertNotIn('intensity', r['baseline'])

    def test_same_timestamp_is_not_prior_hr_reference(self):
        rows = [workout(0) for i in range(10)]
        for i,w in enumerate(rows):w['workout_id']=str(i)
        r = report(rows)
        self.assertEqual(r['heart_rate_speed']['matches'], [])
        self.assertEqual(r['performance']['prior_count'], 0)


class ReportAPITests(unittest.TestCase):
    def test_five_profiles_and_manual_report_refresh_are_isolated(self):
        previous=main.DB_PATH
        with tempfile.TemporaryDirectory() as temp:
            main.DB_PATH=Path(temp)/'test.db'
            try:
                with TestClient(main.app) as client:
                    signatures=[]
                    for uid in ['rider-'+x for x in 'abcde']:
                        data=client.get('/api/report',params={'profile_id':uid}).json()
                        self.assertEqual(data['valid_count']+data['excluded_future_count'],len(main.profile_workouts(uid)))
                        signatures.append((data['baseline']['metrics']['avg_speed_kmh']['median'],data['volume']['week']['minutes']))
                    self.assertEqual(len(set(signatures)),5)
                    self.assertEqual(client.get('/api/report',params={'profile_id':'bad'}).status_code,404)
                    self.assertEqual(client.get('/api/report',params={'as_of':'bad'}).status_code,422)
                    self.assertEqual(client.get('/api/report').json()['valid_count'],0)
                    payload={'duration_min':31,'distance_km':5,'hr_mean':145}
                    saved=client.post('/api/workouts',json=payload)
                    self.assertEqual(saved.status_code,201)
                    r=client.get('/api/report').json()
                    self.assertEqual(r['valid_count'],1)
                    self.assertEqual(r['baseline']['metrics']['duration_min']['median'],31)
                    self.assertEqual(client.get('/api/summary').json()['report']['baseline'],r['baseline'])
            finally:main.DB_PATH=previous
