import math, json, tempfile, unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from fastapi.testclient import TestClient
from app import physiology as ph, main

NOW=datetime(2026,10,22,23,59,tzinfo=timezone.utc)
PARAMS={**ph.DEFAULT,'hr_max':190.,'hr_rest':60.,'hr_max_source':'measured',
        'hr_rest_source':'manual','trimp_model':'male','history_start':'2026-09-01','log_complete':True}

def ride(day, hr=125., minutes=30, segments=None):
    start=NOW.replace(hour=8,minute=0)-timedelta(days=day)
    values=[hr]*(minutes+1) if segments is None else segments
    times=[start.timestamp()+60*i for i in range(len(values))]
    w={'workout_id':f'test:{day}','start_utc':start.isoformat(),
       'end_utc':datetime.fromtimestamp(times[-1],timezone.utc).isoformat(),
       'duration_min':(times[-1]-times[0])/60,'hr_mean':sum(values)/len(values)}
    series={'timestamp':times,'heart_rate':values}
    return w,series

def scenario(name):
    p=dict(PARAMS)
    if name=='insufficient':days=[0,2]
    elif name=='stable':days=range(28)
    elif name=='increase':days=list(range(7))+[9,12,15,18,21,24,27]
    else:days=range(0,28,2)
    rows=[]; inputs=[]
    for day in sorted(days,reverse=True):
        if name=='increase':w,s=ride(day,160 if day<7 else 120,90 if day<7 else 20)
        elif name=='mixed':w,s=ride(day,segments=[100]*20+[125]*20+[165]*21)
        else:w,s=ride(day)
        w['physiology']=ph.session(w,s,p);rows.append(w)
        inputs.append({'days_before_cutoff':day,'minutes':w['duration_min'],'heart_rate_segments':[[x,len([v for v in s['heart_rate'] if v==x])] for x in sorted(set(s['heart_rate']))]})
    if name=='insufficient':p['history_start']='2026-10-20'
    load=ph.training_load(rows,NOW,p)
    return {'name':name,'parameters':p,'cutoff':NOW.isoformat(),'input_rides':inputs,
            'output':{'latest':rows[-1]['physiology'],'load':load,'recommendation':ph.recommendation(rows,load,p)}}

class PhysiologyTests(unittest.TestCase):
    def test_constant_closed_form_and_zones(self):
        w,s=ride(0);r=ph.session(w,s,PARAMS)
        self.assertAlmostEqual(r['trimp'],30*.5*.64*math.exp(1.92*.5))
        self.assertEqual(r['zones'][2]['percent'],100)
        self.assertEqual(sum(z['minutes'] for z in r['zones']),30)
    def test_female_coefficients_explicit(self):
        w,s=ride(0);r=ph.session(w,s,{**PARAMS,'trimp_model':'female'})
        self.assertAlmostEqual(r['trimp'],30*.5*.86*math.exp(1.67*.5))
    def test_no_personal_parameter_guess(self):
        w,s=ride(0)
        for missing in ['hr_max','hr_rest','hr_max_source','hr_rest_source']:
            self.assertIsNone(ph.session(w,s,{**PARAMS,missing:None})['trimp'])
        self.assertIsNone(ph.session(w,s,ph.DEFAULT)['zones'])
    def test_average_only_no_fake_distribution(self):
        w,_=ride(0);w.pop('end_utc');w['hr_mean']=125
        r=ph.session(w,None,PARAMS)
        self.assertIsNone(r['zones']);self.assertEqual(r['trimp_status'],'ok')
        self.assertAlmostEqual(r['trimp'],30*.5*.64*math.exp(.96))
    def test_no_coefficient_default(self):
        w,s=ride(0);r=ph.session(w,s,{**PARAMS,'trimp_model':None})
        self.assertIsNotNone(r['zones']);self.assertIsNone(r['trimp'])
    def test_crossing_interpolation(self):
        w,s=ride(0,segments=[86,164]);r=ph.session(w,s,PARAMS)
        self.assertAlmostEqual(r['zones'][0]['minutes'],1/6)
        self.assertAlmostEqual(r['zones'][1]['minutes'],1/6)
        self.assertAlmostEqual(r['zones'][2]['minutes'],1/3)
        self.assertAlmostEqual(sum(z['percent'] for z in r['zones']),100)
    def test_boundary_classification(self):
        for h,idx in [(99,1),(112,2),(138,3),(177,4),(190,4),(60,0)]:
            w,s=ride(0,hr=h);r=ph.session(w,s,PARAMS)
            self.assertEqual(r['zones'][idx]['percent'],100,(h,r))
    def test_bad_timestamp_and_gap(self):
        w,s=ride(0);s['timestamp'][2]=s['timestamp'][1]
        self.assertEqual(ph.session(w,s,PARAMS)['reason'],'invalid_time')
        w,s=ride(0);s['timestamp'][2]=s['timestamp'][1]-1
        self.assertEqual(ph.session(w,s,PARAMS)['reason'],'invalid_time')
        w,s=ride(0);s['timestamp']=[s['timestamp'][0]+120*i for i in range(len(s['timestamp']))];w.pop('end_utc')
        self.assertEqual(ph.session(w,s,PARAMS)['reason'],'insufficient_hr_coverage')
    def test_hr_bounds_and_missing_values(self):
        w,s=ride(0);s['heart_rate'][3]=195
        self.assertEqual(ph.session(w,s,PARAMS)['reason'],'hr_outside_parameters')
        w,s=ride(0);s['heart_rate']=[None]*len(s['heart_rate'])
        self.assertEqual(ph.session(w,s,PARAMS)['reason'],'insufficient_hr_coverage')
        w,s=ride(0);s['heart_rate'][4]=float('nan')
        r=ph.session(w,s,PARAMS);self.assertEqual(r['status'],'ok');self.assertLess(r['coverage'],1)
    def test_scenarios(self):
        a=scenario('insufficient')['output'];self.assertIsNone(a['load']['ratio'])
        self.assertEqual(a['recommendation']['reason'],'maintain_limited_load');self.assertEqual(a['recommendation']['recent_evaluation'],'insufficient_data')
        b=scenario('stable')['output'];self.assertAlmostEqual(b['load']['ratio'],1)
        self.assertEqual(b['recommendation']['reason'],'maintain')
        c=scenario('increase')['output'];self.assertGreater(c['load']['ratio'],1.3)
        self.assertEqual(c['recommendation']['reason'],'consider_easier')
        d=scenario('mixed')['output'];self.assertGreater(sum(z['minutes']>0 for z in d['latest']['zones']),2)
    def test_future_and_unconfirmed_log(self):
        w,s=ride(-1);w['physiology']=ph.session(w,s,PARAMS)
        r=ph.training_load([w],NOW,{**PARAMS,'log_complete':False})
        self.assertEqual(r['month']['count'],0);self.assertIsNone(r['ratio'])
    def test_zero_baseline(self):
        r=ph.training_load([],NOW,PARAMS)
        self.assertEqual(r['reason'],'zero_baseline');self.assertIsNone(r['ratio'])
    def test_goals(self):
        w,s=ride(0);w['physiology']=ph.session(w,s,PARAMS)
        for goal,reason in [('easy','above_goal'),('endurance','maintain')]:
            r=ph.recommendation([w],{'ratio':1},dict(PARAMS,goal=goal))
            self.assertEqual(r['reason'],reason)
    def test_missing_coefficients_and_easy_goal_during_increase(self):
        w,s=ride(0);w['physiology']=ph.session(w,s,PARAMS)
        r=ph.recommendation([w],{'ratio':None},dict(PARAMS,trimp_model=None))
        self.assertEqual(r['reason'],'maintain_limited_load');self.assertEqual(r['target_hrr'],[.4,.6]);self.assertEqual(r['latest_evaluation'],'matches_goal')
        r=ph.recommendation([w],{'ratio':2},dict(PARAMS,goal='easy'))
        self.assertEqual(r['reason'],'above_goal');self.assertEqual(r['target_kind'],'goal_upper_bound');self.assertEqual(r['target_hrr'],[0,.4])

    def test_parameters_api_persistence_and_isolation(self):
        old=main.DB_PATH
        with tempfile.TemporaryDirectory() as d:
            main.DB_PATH=Path(d)/'db.sqlite'
            try:
                with TestClient(main.app) as c:
                    self.assertIsNone(c.get('/api/profiles/mine/physiology').json()['hr_max'])
                    self.assertEqual(c.post('/api/profiles/rider-a/physiology',json=PARAMS).status_code,200)
                    self.assertEqual(c.get('/api/profiles/rider-b/physiology').json()['hr_max'],190)
                    self.assertEqual(c.get('/api/profiles/rider-a/physiology').json()['hr_max_source'],'measured')
                    for data in [dict(PARAMS,hr_max=70,hr_rest=80),dict(PARAMS,hr_max_source=None),dict(PARAMS,history_start=None)]:
                        self.assertEqual(c.post('/api/profiles/rider-a/physiology',json=data).status_code,422)
                    data=c.get('/api/demo/users/rider-a').json()
                    self.assertIn('physiology',data['report']);self.assertIn('physiology',data['workouts'][0])
                    self.assertEqual(c.get('/api/profiles/not-a-rider/physiology').status_code,404)
                with TestClient(main.app) as c:
                    self.assertEqual(c.get('/api/profiles/rider-a/physiology').json()['hr_max'],190)
            finally:main.DB_PATH=old

if __name__=='__main__':unittest.main()
