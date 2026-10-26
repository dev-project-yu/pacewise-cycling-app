"""Explicit HRR calibration, ACSM categories and session-mean Banister TRIMP.
No inference of personal HRmax/rest or coefficient from observed ride extrema.
"""
from datetime import datetime, timedelta, timezone, time
from math import exp, isfinite, isclose
from app.profile_analysis import instant, observed_at
from app.cycling_quality import QUALITY

CONFIG = {'minimum_hr_coverage': .9, 'load_increase_ratio': 1.3,
          'minimum_comparable_days': 28, 'minimum_load_sessions': 3}
# Numerical comparison tolerance only; never round the calculated load ratio.
LOAD_STATE_ABSOLUTE_TOLERANCE = 1e-12
ZONES = [('very_light', 0, .3), ('light', .3, .4), ('moderate', .4, .6),
         ('vigorous', .6, .9), ('near_maximal', .9, 1.00000001)]
COEFFICIENTS = {'male': (.64, 1.92), 'female': (.86, 1.67)}
DEFAULT = {'hr_max': None, 'hr_rest': None, 'hr_max_source': None,
           'hr_rest_source': None, 'goal': 'health', 'trimp_model': None,
           'log_complete': False, 'history_start': None, 'is_simulated':False, 'experience':'not_set'}

def num(v):
    if isinstance(v, bool): return None
    try:
        v = float(v)
        return v if isfinite(v) else None
    except (TypeError, ValueError): return None

def parameters_valid(p):
    if 'simulated' in (p.get('hr_max_source'),p.get('hr_rest_source')) and not p.get('is_simulated'): return False
    hi, lo = num(p.get('hr_max')), num(p.get('hr_rest'))
    return (hi is not None and lo is not None and 60 <= hi <= 240 and
            25 <= lo <= 120 and hi > lo and
            all(p.get(k) in ('measured', 'estimated', 'manual', 'simulated') for k in ('hr_max_source','hr_rest_source')))

def unavailable(reason):
    return {'status': 'unavailable', 'reason': reason, 'zones': None, 'trimp': None,
            'trimp_status': 'unavailable', 'trimp_reason': reason,
            'mean_hrr': None, 'evaluated_minutes': None, 'coverage': None}

def _session(ride, series, p):
    if not parameters_valid(p): return unavailable('missing_parameters')
    rest, maximum = num(p['hr_rest']), num(p['hr_max'])
    duration = num(ride.get('duration_min'))
    if duration is None or not 0 < duration <= 1440: return unavailable('invalid_duration')
    result = unavailable('missing_hr_series')
    # A reported mean may support TRIMP, never a fabricated zone distribution.
    mean_hr = num(ride.get('hr_mean'))
    minutes = duration
    ts, hr = (series or {}).get('timestamp', []), (series or {}).get('heart_rate', [])
    if ts or hr:
        if len(ts) < 2 or len(hr) != len(ts): return unavailable('invalid_hr_series')
        ts = [num(t) for t in ts]
        if any(t is None for t in ts) or any(b <= a for a,b in zip(ts,ts[1:])):
            return unavailable('invalid_time')
        if ts[-1]-ts[0] > QUALITY['maximum_duration_s']: return unavailable('invalid_duration')
        # Full ride only: reject misaligned timestamps, never use future samples.
        try:
            if abs(ts[0]-instant(ride['start_utc']).timestamp()) > 1: return unavailable('invalid_time')
            if ride.get('end_utc') and abs(ts[-1]-instant(ride['end_utc']).timestamp()) > 1: return unavailable('invalid_time')
        except (KeyError, ValueError, OverflowError): return unavailable('invalid_time')
        zone_seconds = [0.] * len(ZONES); covered = weighted = 0.
        outside = False
        for i in range(len(ts)-1):
            dt = ts[i+1]-ts[i]
            if dt > QUALITY['max_gap_s']: continue
            a,b = num(hr[i]),num(hr[i+1])
            if a is None or b is None or not all(QUALITY['hr_bounds'][0] <= x <= QUALITY['hr_bounds'][1] for x in (a,b)): continue
            if not (rest <= a <= maximum and rest <= b <= maximum):
                outside = True
                continue
            covered += dt; weighted += dt * (a+b)/2
            x,y = (a-rest)/(maximum-rest),(b-rest)/(maximum-rest)
            # Linear interpolation; split intervals exactly at zone crossings.
            cuts = [0.,1.]
            if x != y:
                cuts += [(bound-x)/(y-x) for bound in (.3,.4,.6,.9) if 0 < (bound-x)/(y-x) < 1]
            cuts.sort()
            for left,right in zip(cuts,cuts[1:]):
                value = x+(y-x)*(left+right)/2
                z = next(j for j,(_,lo,hi) in enumerate(ZONES) if lo <= value < hi)
                zone_seconds[z] += dt*(right-left)
        if outside: return unavailable('hr_outside_parameters')
        coverage = covered/(duration*60)
        if coverage > 1.01: return unavailable('invalid_duration')
        if covered <= 0 or coverage < CONFIG['minimum_hr_coverage']:
            result = unavailable('insufficient_hr_coverage'); result['coverage'] = coverage
            return result
        mean_hr, minutes = weighted/covered, covered/60
        result = {'status':'ok','reason':None,'zones':[
            {'key':key,'lower_hrr':lo,'upper_hrr':min(hi,1),'minutes':seconds/60,
             'percent':seconds/covered*100} for (key,lo,hi),seconds in zip(ZONES,zone_seconds)],
            'evaluated_minutes':minutes,'coverage':coverage,'interpolation':'linear_between_valid_samples'}
    if mean_hr is None or not QUALITY['hr_bounds'][0] <= mean_hr <= QUALITY['hr_bounds'][1]: return unavailable('missing_hr')
    if not rest <= mean_hr <= maximum: return unavailable('hr_outside_parameters')
    x = (mean_hr-rest)/(maximum-rest)
    result.update(is_simulated=bool(p.get('is_simulated')),experience=p.get('experience','not_set'),data_basis='Endomondo HR with simulated calibration' if p.get('is_simulated') else 'Recorded HR with personal calibration',hr_max=maximum,hr_rest=rest,mean_hrr=x,mean_hr=mean_hr,calibration='current_profile_parameters',
                  dominant_zone=max(result['zones'],key=lambda z:z['minutes'])['key'] if result.get('zones') else None,
                  evaluated_minutes=minutes,parameter_sources={k:p[k] for k in ('hr_max_source','hr_rest_source')},
                  trimp_method='Banister_session_mean',trimp_model=p.get('trimp_model'),
                  trimp_status='unavailable',trimp_reason='missing_trimp_model',trimp=None)
    if p.get('trimp_model') in COEFFICIENTS:
        a,b = COEFFICIENTS[p['trimp_model']]
        result.update(trimp=minutes*x*a*exp(b*x),trimp_status='ok',trimp_reason=None,
                      coefficients={'a':a,'b':b},trimp_input='time_weighted_series' if result['status']=='ok' else 'reported_mean')
    return result

def session(ride, series, p):
    result=_session(ride,series,p)
    result.update(is_simulated=bool(p.get('is_simulated')),experience=p.get('experience','not_set'),
                  hr_max=p.get('hr_max'),hr_rest=p.get('hr_rest'),
                  parameter_sources={k:p.get(k) for k in ('hr_max_source','hr_rest_source')},
                  heart_rate_source='endomondo_recorded_series' if series else 'manual_reported_mean',
                  data_basis='recorded_hr_simulated_calibration' if p.get('is_simulated') else 'recorded_hr_personal_calibration')
    return result

def load_state(ratio):
    """Descriptive ratio bands inspired by Polar Table 3, not risk categories.
    Exact 1.0 belongs to maintaining; exact 1.3 to progressive increase.
    """
    if ratio is None: return 'insufficient_data'
    # Treat arithmetic noise on either side as equality with the boundary.
    # Keep this local: the original ratio and all load calculations stay intact.
    for boundary in (.8, 1., CONFIG['load_increase_ratio']):
        if isclose(ratio, boundary, rel_tol=0., abs_tol=LOAD_STATE_ABSOLUTE_TOLERANCE):
            ratio = boundary
            break
    if ratio < .8: return 'decreased'
    if ratio <= 1.: return 'maintaining'
    if ratio <= CONFIG['load_increase_ratio']: return 'progressive'
    return 'increased'

def training_load(rides, cutoff, p):
    midnight = datetime.combine(cutoff.date(),time.min,timezone.utc)
    start28, start7 = midnight-timedelta(days=27),midnight-timedelta(days=6)
    rows = [w for w in rides if start28 <= instant(w['start_utc']) <= cutoff and observed_at(w) <= cutoff]
    windows = {}
    for key,start,days in [('week',start7,7),('month',start28,28)]:
        subset = [w for w in rows if instant(w['start_utc']) >= start]
        valid = [w for w in subset if w['physiology']['trimp_status']=='ok']
        total = sum(w['physiology']['trimp'] for w in valid)
        complete = len(valid)==len(subset) and parameters_valid(p) and p.get('trimp_model') in COEFFICIENTS
        windows[key] = {'start_utc':start.isoformat(),'end_utc':cutoff.isoformat(),
                        'days':days,'count':len(subset),'evaluated_count':len(valid),
                        'known_trimp':total if valid or not subset else None,
                        'incomplete_count':len(subset)-len(valid),
                        'daily_average':total/days if complete else None,
                        'status':'ok' if complete else 'unavailable'}
    observed = [w for w in rides if instant(w['start_utc']) <= cutoff and observed_at(w) <= cutoff]
    span = (midnight.date()-min(instant(w['start_utc']).date() for w in observed)).days+1 if observed else 0
    valid_history = [w for w in observed if w.get('physiology',{}).get('trimp_status')=='ok']
    valid_span = (midnight.date()-min(instant(w['start_utc']).date() for w in valid_history)).days+1 if valid_history else 0
    valid_days = len({instant(w['start_utc']).date() for w in rows if w.get('physiology',{}).get('trimp_status')=='ok'})
    earlier_count = sum(w.get('physiology',{}).get('trimp_status')=='ok' and instant(w['start_utc']) < start7 for w in rows)
    baseline_sufficient = valid_span >= 28 and valid_days >= CONFIG['minimum_load_sessions'] and earlier_count > 0
    ratio = None; reason = 'missing_parameters' if not parameters_valid(p) else 'missing_trimp_model' if p.get('trimp_model') not in COEFFICIENTS else 'incomplete_ride_data'
    if windows['week']['status']==windows['month']['status']=='ok':
        denominator = windows['month']['daily_average']
        if denominator > 0 and not baseline_sufficient:
            reason='insufficient_baseline'
        elif denominator > 0:
            ratio = windows['week']['daily_average']/denominator; reason=None
        else: reason='zero_baseline'
    daily = []
    for i in range(28):
        day = start28+timedelta(days=i)
        r = [w for w in rows if instant(w['start_utc']).date()==day.date()]
        complete_day = not r or bool(parameters_valid(p) and p.get('trimp_model') in COEFFICIENTS)
        valid = [w for w in r if w['physiology']['trimp_status']=='ok']
        value = sum(w['physiology']['trimp'] for w in valid) if complete_day and len(valid)==len(r) else None
        daily.append({'date':day.date().isoformat(),'trimp':value})
    return {**windows,'ratio':ratio,'change_pct':(ratio-1)*100 if ratio is not None else None,
            'load_state':load_state(ratio),
            'status':'ok' if ratio is not None else 'estimated' if reason=='insufficient_baseline' else 'unavailable','reason':reason,'daily':daily,
            'baseline_sufficient':baseline_sufficient,'observed_span_days':span,
            'valid_history_span_days':valid_span,'evaluated_days_28':valid_days,'evaluated_rides_before_week':earlier_count,
            'baseline_rule':'28_valid_history_days_3_distinct_days_and_prior_reference',
            'minimum_baseline_days':28,'minimum_baseline_sessions':CONFIG['minimum_load_sessions'],
            'zero_unrecorded_days':True,
            'method':'coupled_7_28_calendar_day_means','current_day_partial':cutoff.time()!=time.max,
            'log_complete_confirmed':False,
            'log_complete_assumed':False,
            'record_scope':'selected_demo_records' if p.get('is_simulated') else 'personal_log',
            'limited_samples':not baseline_sufficient}

# Product goal-matching policies, not diagnostic or performance thresholds.
GOAL_RULES = {
    'health': {'lower_hrr':.4,'upper_hrr':.6,'focus_zones':['moderate'],
               'minimum_focus_pct':50.,'maximum_above_pct':30.,'maximum_near_maximal_pct':5.},
    'endurance': {'lower_hrr':.4,'upper_hrr':.6,'focus_zones':['moderate'],
                  'minimum_focus_pct':60.,'maximum_above_pct':20.,'maximum_near_maximal_pct':5.},
    'easy': {'lower_hrr':0.,'upper_hrr':.4,'focus_zones':['very_light','light'],
             'minimum_focus_pct':80.,'maximum_above_pct':20.,'maximum_near_maximal_pct':2.},
}
GOAL_MINIMUM_RECENT_SESSIONS = 3

def intensity_evaluation(rides, p):
    """Pool zone minutes from the actual last N rides; never select older substitutes.
    Upstream analyze() has already filtered unfinished/future observations.
    """
    ordered=sorted(rides,key=lambda w:instant(w['start_utc']))
    goal=p.get('goal','health');rule=GOAL_RULES[goal]
    def window(n):
        selected=ordered[-n:]
        valid=[w for w in selected if w.get('physiology',{}).get('status')=='ok'
               and w['physiology'].get('zones') and (num(w['physiology'].get('evaluated_minutes')) or 0)>0]
        minutes=sum(w['physiology']['evaluated_minutes'] for w in valid)
        pooled=[{'key':key,'lower_hrr':lo,'upper_hrr':min(hi,1),
                 'minutes':sum(z['minutes'] for w in valid for z in w['physiology']['zones'] if z['key']==key)}
                for key,lo,hi in ZONES]
        for z in pooled:z['percent']=100*z['minutes']/minutes if minutes else None
        focus=sum(z['percent'] or 0 for z in pooled if z['key'] in rule['focus_zones']) if minutes else None
        above=sum(z['percent'] or 0 for z in pooled if z['lower_hrr']>=rule['upper_hrr']) if minutes else None
        near=pooled[-1]['percent']
        below=sum(z['percent'] or 0 for z in pooled if z['upper_hrr']<=rule['lower_hrr']) if minutes else None
        enough=bool(parameters_valid(p) and minutes and len(valid)==len(selected)
                    and len(selected)>=(1 if n==1 else GOAL_MINIMUM_RECENT_SESSIONS))
        status,direction='insufficient_data',None
        if enough:
            if above>rule['maximum_above_pct']+1e-9 or near>rule['maximum_near_maximal_pct']+1e-9:
                status,direction='deviates_goal','above_target'
            elif focus+1e-9<rule['minimum_focus_pct']:
                status,direction='deviates_goal','target_time_shortfall'
            else:status,direction='matches_goal','within_target'
        return {'requested_sessions':n,'selected_sessions':len(selected),'evaluated_sessions':len(valid),
                'minimum_sessions':1 if n==1 else GOAL_MINIMUM_RECENT_SESSIONS,
                'start_utc':selected[0]['start_utc'] if selected else None,
                'end_utc':observed_at(selected[-1]).isoformat() if selected else None,
                'evaluated_minutes':minutes if valid else None,'zones':pooled if valid else None,
                'status':status,'direction':direction,'focus_percent':focus,'above_percent':above,
                'below_percent':below,'entirely_below_target':bool(enough and below is not None and below >= 100-1e-9),
                'allocation_rules_are_project_policy':True,
                'focus_minutes':minutes*focus/100 if focus is not None else None,
                'above_minutes':minutes*above/100 if above is not None else None,
                'near_maximal_percent':near,'partial_distribution':len(valid)!=len(selected),
                'thresholds':dict(rule),'goal':goal,'method':'pooled_valid_zone_minutes',
                'exclusions':[{'workout_id':w.get('workout_id'),'reason':w.get('physiology',{}).get('reason')}
                              for w in selected if w not in valid]}
    return {'latest':window(1),'recent_five':window(5),'minimum_recent_sessions':GOAL_MINIMUM_RECENT_SESSIONS,
            'rules_version':'goal_allocation_policy_v2','is_simulated':bool(p.get('is_simulated'))}

def activity_context(rides, cutoff):
    """Recorded activity evidence, not a progression or recovery prescription.
    Compare two adjacent complete UTC weeks; also expose the load-aligned window.
    """
    midnight = datetime.combine(cutoff.date(), time.min, timezone.utc)
    rows = [w for w in rides if instant(w['start_utc']) <= cutoff and observed_at(w) <= cutoff]
    def window(start, end, inclusive=False):
        selected = [w for w in rows if instant(w['start_utc']) >= start and
                    (instant(w['start_utc']) <= end if inclusive else instant(w['start_utc']) < end)]
        values = [num(w.get('duration_min')) for w in selected]
        complete = all(v is not None and v > 0 for v in values)
        return {'start_utc':start.isoformat(), 'end_utc':end.isoformat(),
                'count':len(selected), 'active_days':len({instant(w['start_utc']).date() for w in selected}),
                'minutes':sum(values) if complete else None, 'duration_data_complete':complete}
    current = window(midnight-timedelta(days=7), midnight)
    previous = window(midnight-timedelta(days=14), midnight-timedelta(days=7))
    available = bool(rows and min(instant(w['start_utc']) for w in rows) <= midnight-timedelta(days=14)
                     and previous['count'] and current['duration_data_complete'] and previous['duration_data_complete'])
    changes = {key:(current[key] > previous[key]+1e-9 if available else None)
               for key in ('minutes','count','active_days')}
    return {'cutoff_utc':cutoff.isoformat(),
            'recent_window':window(midnight-timedelta(days=6), cutoff, True),
            'complete_week':current, 'previous_complete_week':previous,
            'comparison_available':available, 'increased_dimensions':[key for key,v in changes.items() if v],
            'activity_increase':any(v for v in changes.values()) if available else None,
            'comparison_method':'adjacent_complete_utc_weeks', 'unrecorded_days_are_zero_added_load':True}


def recommendation(rides, load, p, evaluation=None):
    evaluation = evaluation or intensity_evaluation(rides,p)
    last, recent = evaluation['latest'], evaluation['recent_five']
    cutoff = instant(load['month']['end_utc']) if load.get('month',{}).get('end_utc') else max(
        (observed_at(w) for w in rides), default=datetime.now(timezone.utc))
    context = activity_context(rides, cutoff)
    goal = p.get('goal','health');rule=GOAL_RULES[goal]
    base = (rule['lower_hrr'],rule['upper_hrr'])
    calibrated = parameters_valid(p)
    ratio = load.get('ratio') if p.get('trimp_model') in COEFFICIENTS else None
    state = load_state(ratio)
    elevated = state=='increased'
    recent_start = instant(recent['start_utc']) if recent.get('start_utc') else None
    load_start = datetime.combine(cutoff.date(),time.min,timezone.utc)-timedelta(days=27)
    recent_relevant = bool(recent_start and recent_start >= load_start)
    recent_high = recent['direction']=='above_target' and recent_relevant
    improved = last['status']=='matches_goal' and recent['direction']=='above_target'
    limitations=[]
    if ratio is None:limitations.append('Training load is unknown; no conclusion about stable load or recovery is available.')
    if p.get('trimp_model') not in COEFFICIENTS:limitations.append('TRIMP coefficients are missing; heart-rate distribution remains available.')
    if not context['comparison_available']:limitations.append('There is not enough comparable activity history to judge duration or frequency changes.')
    if recent['status']=='insufficient_data':limitations.append('The recent allocation evaluation is incomplete; known distributions are descriptive only.')
    if recent_start and not recent_relevant:limitations.append('The last five rides span beyond the load window; they do not establish current recovery needs.')
    if load.get('current_day_partial'):limitations.append('The current UTC day is partial; activity comparisons use complete days.')
    if last.get('near_maximal_percent') is not None and last['near_maximal_percent']>rule['maximum_near_maximal_pct']:
        limitations.append('Near-maximal minutes warrant checking heart-rate calibration; the allocation cutoff is not a safety threshold.')
    reason='need_parameters' if not calibrated else 'need_observations'
    target=None;kind=None;action='unavailable'
    if calibrated and last['status']!='insufficient_data':
        target=base;kind='goal_reference';action='maintain'
        if improved:
            reason='latest_improved'
        elif last['direction']=='above_target':
            if elevated and recent_high and context['activity_increase'] is True:
                reason='consider_easier';action='consider_easier';target=(.3,.4);kind='optional_light'
            else:
                reason='above_goal';action='return_to_goal'
        elif last['direction']=='target_time_shortfall':
            if elevated or context['activity_increase'] is True:
                reason='do_not_raise';action='hold';target=None;kind=None
            elif last.get('entirely_below_target') and ratio is not None:
                reason='gradual_goal';action='review'
            else:
                reason='review_distribution';action='review'
        elif elevated:
            reason='hold_intensity';action='hold'
        elif context['activity_increase'] is True:
            reason='hold_activity';action='hold'
        elif ratio is None:
            reason='maintain_limited_load'
        else:
            reason='maintain'
        if kind=='goal_reference' and base[0]==0:kind='goal_upper_bound'
    messages={
        'need_parameters':'Set personal heart rates before using a heart-rate range.',
        'need_observations':'The latest ride has no usable heart-rate trace. No next-ride intensity is inferred from older rides.',
        'consider_easier':'Latest and recent intensity allocations are high, and load plus recorded activity have increased. Consider an easier or shorter ride, or rest; do not add duration or frequency.',
        'above_goal':'Use your original goal band as a reference next time; do not add duration or frequency.',
        'latest_improved':'Your latest ride has returned to your goal allocation. Keep that adjustment; earlier rides still differed. If load or activity has increased, consider a shorter ride or rest.',
        'do_not_raise':'Do not raise intensity to fill the goal band. Keep effort comfortable, or choose a shorter ride or rest.',
        'gradual_goal':'If this was not intentionally easy riding, you may gradually approach your goal band without adding time.',
        'review_distribution':'Time in your goal band was limited; this does not by itself mean the ride was too easy.',
        'hold_intensity':'Keep your goal intensity only as a reference. Choose a shorter ride or rest if needed; do not add duration or frequency.',
        'hold_activity':'Recorded duration or frequency has increased. Do not add more duration or frequency while keeping your goal as a reference.',
        'maintain_limited_load':'Observed intensity can be compared with your goal, but training load and recovery remain unknown.',
        'maintain':'Keep your selected goal intensity without increasing duration and frequency together.'}
    titles={
        'need_parameters':'Complete your intensity reference','need_observations':'More heart-rate data is needed',
        'consider_easier':'Choose an easier or shorter ride, or rest','above_goal':'Return to your personal goal',
        'latest_improved':'Keep the latest adjustment','do_not_raise':'Do not raise intensity yet',
        'gradual_goal':'Approach your goal only if appropriate','review_distribution':'Review the goal-time distribution',
        'hold_intensity':'Hold intensity and avoid adding load','hold_activity':'Avoid adding duration or frequency',
        'maintain_limited_load':'Keep the goal reference with limited load data','maintain':'Keep your selected goal'}
    def evidence(w, latest):
        if w['status']=='insufficient_data':return {'key':'Latest allocation: insufficient data.' if latest else 'Recent allocation: insufficient data.', 'params':{}}
        return {'key':'Latest ride: {focus}% in the goal band; {above}% above it.' if latest else 'Last {count} rides: {focus}% in the goal band; {above}% above it.',
                'params':{'focus':w['focus_percent'],'above':w['above_percent'],'count':w['selected_sessions']}}
    return {'reason':reason,'headline':titles[reason],'message':{'key':messages[reason],'params':{}},
            'evaluation_message':evidence(last,True) if last['status']!='insufficient_data' else None,
            'recent_evaluation_message':evidence(recent,False),'evaluation_scope':'latest_and_recent',
            'latest_evaluation':last['status'],'recent_evaluation':recent['status'],
            'latest_improved':improved,'recent_relevant_to_load_window':recent_relevant,
            'recent_span_days':(cutoff.date()-recent_start.date()).days+1 if recent_start else None,
            'goal':goal,'experience':p.get('experience','not_set'),'is_simulated':bool(p.get('is_simulated')),
            'load_state':state,'limited_load_samples':load.get('limited_samples',False),'load_reference_available':ratio is not None,
            'load_increase_threshold':CONFIG['load_increase_ratio'],'load_ratio':ratio,
            'activity_context':context,'limitations':limitations,
            'conservative_options':['shorter_ride','rest','do_not_add_duration_or_frequency'] if calibrated else [],
            'target_kind':kind,'target_hrr':list(target) if target else None,
            'target_bpm':[p['hr_rest']+x*(p['hr_max']-p['hr_rest']) for x in target] if target else None,
            'goal_reference_hrr':list(base) if calibrated else None,
            'goal_reference_bpm':[p['hr_rest']+x*(p['hr_max']-p['hr_rest']) for x in base] if calibrated else None,
            'latest_high_percent':last.get('above_percent'),'action':action}
