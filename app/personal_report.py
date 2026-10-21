"""Descriptive within-person report. Thresholds are product heuristics, not physiology."""
from datetime import datetime, timezone, timedelta, time
from math import isfinite
from statistics import median
from app.profile_analysis import instant, observed_at, REFERENCE_DAYS

CONFIG = {
    'baseline_days': REFERENCE_DAYS, 'minimum_baseline': 5, 'recent_sessions': 5,
    'minimum_comparison': 3, 'stale_days': 28, 'match_days': REFERENCE_DAYS,
    'speed_tolerance': .10, 'duration_tolerance': .25,
    'minimum_hr_matches': 3, 'minimum_hr_targets': 2,
    'prior_weeks': 4, 'minimum_prior_weeks': 2,
    'minimum_volume_reference': 3,
}
FIELDS = ('duration_min', 'distance_km', 'avg_speed_kmh', 'hr_mean')


def number(value):
    try:
        value = float(value)
        return value if isfinite(value) and value > 0 else None
    except (ValueError, TypeError):
        return None


def percentile(values, fraction):
    values = sorted(values)
    position = (len(values) - 1) * fraction
    left = int(position)
    right = min(left + 1, len(values) - 1)
    return values[left] + (values[right] - values[left]) * (position - left)


def distribution(records, field):
    values = [w[field] for w in records if w.get(field) is not None]
    return {'count': len(values), 'median': median(values) if values else None,
            'q1': percentile(values, .25) if values else None,
            'q3': percentile(values, .75) if values else None}


def message(key, **params):
    return {'key': key, 'params': params}


def same_type(a, b):
    return a['activity'] == b['activity'] == 'cycling'


def percentage(current, previous):
    return (current / previous - 1) * 100 if previous and current is not None else None


def build_report(analysis, *, now=None):
    """Input is analyze() output; future records have already been excluded."""
    now = now or datetime.now(timezone.utc)
    cutoff = analysis['cutoff']
    records = []
    for raw in analysis['workouts']:
        if instant(raw['start_utc']) > cutoff:
            continue
        w = {**raw, 'activity': raw.get('activity') or 'cycling'}
        for field in FIELDS:
            w[field] = number(w.get(field))
        if w['duration_min'] is not None:
            records.append(w)
    records.sort(key=lambda w: (instant(w['start_utc']), str(w['workout_id'])))
    latest = records[-1] if records else None
    focus = latest['activity'] if latest else 'cycling'
    focus_records = [w for w in records if w['activity'] == focus]
    start = cutoff - timedelta(days=CONFIG['baseline_days'])
    pool = [w for w in focus_records if instant(w['start_utc']) >= start]
    historical_fallback = False
    if len(pool) < CONFIG['minimum_baseline'] and focus_records:
        # Older reference is explicitly labelled, never silently treated as current.
        end = instant(focus_records[-1]['start_utc'])
        pool = [w for w in focus_records if instant(w['start_utc']) >= end - timedelta(days=CONFIG['baseline_days'])]
        historical_fallback = any(instant(w['start_utc']) < start for w in pool)
    freshness = max(0, (now.date() - instant(latest['start_utc']).date()).days) if latest else None
    reference_age = (cutoff.date() - instant(latest['start_utc']).date()).days if latest else None
    baseline = {'activity': focus, 'count': len(pool), 'historical_fallback': historical_fallback,
                'insufficient': len(pool) < CONFIG['minimum_baseline'],
                'start': pool[0]['date'] if pool else None, 'end': pool[-1]['date'] if pool else None,
                'metrics': {field: distribution(pool, field) for field in FIELDS}}

    dates=[instant(w['start_utc']) for w in pool]
    span=(dates[-1].date()-dates[0].date()).days+1 if dates else 0
    gaps=[(b-a).total_seconds()/86400 for a,b in zip(dates,dates[1:]) if b>a]
    baseline['habits']={'observed_days':span,'sessions_per_observed_week':7*len(pool)/span if span>=7 else None,
                        'median_gap_days':median(gaps) if gaps else None}

    # All reference samples precede the earliest target, including same-day timestamps.
    comparable = [w for w in focus_records if latest and same_type(w, latest) and instant(w['start_utc']) >= start]
    target_count = min(CONFIG['recent_sessions'], max(0, len(comparable) - CONFIG['minimum_comparison']))
    targets = comparable[-target_count:] if target_count >= CONFIG['minimum_comparison'] else []
    earlier = [w for w in comparable if targets and instant(w['start_utc']) < instant(targets[0]['start_utc']) and observed_at(w)<=instant(targets[0]['start_utc'])]
    changes = {}
    for field in ('avg_speed_kmh', 'duration_min', 'distance_km'):
        recent, prior = distribution(targets, field), distribution(earlier, field)
        sufficient = min(recent['count'], prior['count']) >= CONFIG['minimum_comparison']
        changes[field] = {'recent': recent, 'prior': prior,
                          'change_pct': percentage(recent['median'], prior['median']) if sufficient else None}
    performance = {'target_ids': [w['workout_id'] for w in targets],
                   'reference_ids': [w['workout_id'] for w in earlier],
                   'target_start': targets[0]['start_utc'] if targets else None,
                   'target_end': targets[-1]['start_utc'] if targets else None,
                   'reference_end': earlier[-1]['start_utc'] if earlier else None,
                   'type': 'cycling',
                   'count': len(targets), 'prior_count': len(earlier), 'metrics': changes}

    points = [{'id': w['workout_id'], 'date': w['date'], 'start_utc': w['start_utc'],
               'speed': w['avg_speed_kmh'], 'hr': w['hr_mean'], 'duration': w['duration_min'],
               'type': w.get('speed_source')} for w in pool if w['avg_speed_kmh'] and w['hr_mean']]
    pairs = []
    for target in focus_records[-CONFIG['recent_sessions']:]:
        if instant(target['start_utc']) < start or not target['avg_speed_kmh'] or not target['hr_mean']:
            continue
        candidates = [w for w in focus_records if same_type(w, target) and w.get('route_key') and w['route_key']==target.get('route_key') and w.get('speed_source')==target.get('speed_source') and w['avg_speed_kmh'] and w['hr_mean']
                      and observed_at(w)<=instant(target['start_utc'])
                      and timedelta(0) < instant(target['start_utc']) - instant(w['start_utc']) <= timedelta(days=CONFIG['match_days'])
                      and abs(w['avg_speed_kmh'] / target['avg_speed_kmh'] - 1) <= CONFIG['speed_tolerance']
                      and abs(w['duration_min'] / target['duration_min'] - 1) <= CONFIG['duration_tolerance']]
        if len(candidates) >= CONFIG['minimum_hr_matches']:
            prior_hr = median(w['hr_mean'] for w in candidates)
            pairs.append({'target_id': target['workout_id'], 'date': target['date'], 'target_utc': target['start_utc'],
                          'hr': target['hr_mean'], 'speed': target['avg_speed_kmh'], 'duration': target['duration_min'],
                          'reference_hr': prior_hr, 'delta_bpm': target['hr_mean'] - prior_hr,
                          'reference_count': len(candidates), 'reference_ids': [w['workout_id'] for w in candidates]})
    hr = {'points': points, 'matches': pairs, 'matched_targets': len(pairs),
          'unique_references': len({uid for pair in pairs for uid in pair['reference_ids']}),
          'sufficient': len(pairs) >= CONFIG['minimum_hr_targets'],
          'delta_bpm': median(p['delta_bpm'] for p in pairs) if len(pairs) >= CONFIG['minimum_hr_targets'] else None}

    end = cutoff
    def window(days, offset=0):
        stop = datetime.combine(end.date() - timedelta(days=offset), time.max, timezone.utc)
        stop = min(stop, cutoff)
        begin = datetime.combine(end.date() - timedelta(days=offset + days - 1), time.min, timezone.utc)
        rows = [w for w in records if begin <= instant(w['start_utc']) <= stop]
        return {'start': begin.isoformat(), 'end': stop.isoformat(), 'count': len(rows),
                'minutes': sum(w['duration_min'] for w in rows)}
    week, month = window(7), window(28)
    earliest = instant(records[0]['start_utc']) if records else None
    prior_weeks = [window(7, 7 * n) for n in range(1, CONFIG['prior_weeks'] + 1)]
    # A zero-record week counts only inside the recorded observation span.
    prior_weeks = [w for w in prior_weeks if earliest and earliest.date() <= instant(w['start']).date()]
    prior_median = median(w['minutes'] for w in prior_weeks) if len(prior_weeks) >= CONFIG['minimum_prior_weeks'] else None
    prior_month = window(28, 28)
    if not earliest or earliest.date() > instant(prior_month['start']).date():
        prior_month = None
    volume = {'week': week, 'month': month, 'prior_weeks': prior_weeks, 'prior_week_median': prior_median,
              'week_change_pct': percentage(week['minutes'], prior_median), 'prior_month': prior_month,
              'month_change_pct': percentage(month['minutes'], prior_month['minutes']) if prior_month else None}

    # Cycling observations: speed is an external outcome, not power or physiological intensity.
    recent_speed=changes['avg_speed_kmh'];speed_change=recent_speed['change_pct']
    above_week=bool(len(prior_weeks)>=CONFIG['minimum_volume_reference'] and week['minutes']>max(w['minutes'] for w in prior_weeks))
    findings=[]
    if volume['week_change_pct'] is not None:
        findings.append(message('Recorded cycling time changed {change}%: {minutes} min this week versus a prior-week median of {prior} min.',change=volume['week_change_pct'],minutes=week['minutes'],prior=prior_median))
    if speed_change is not None:
        findings.append(message('Recent median speed is {speed} km/h, compared with {prior} km/h earlier ({change}%).',speed=recent_speed['recent']['median'],prior=recent_speed['prior']['median'],change=speed_change))
    if hr['sufficient']:
        findings.append(message('Across {count} rides on similar routes, heart rate differs by {delta} bpm.',delta=hr['delta_bpm'],count=len(pairs)))
    if not findings and latest:
        findings.append(message('Latest ride: {minutes} effective min, {distance} km, {speed} km/h and {hr} bpm. More comparable history is needed.',minutes=latest['duration_min'],distance=latest['distance_km'],speed=latest['avg_speed_kmh'],hr=latest['hr_mean']))
    if not findings:findings.append(message('Record your first ride to start your personal report.'))
    typical=baseline['metrics']['duration_min']['median']
    typical_speed=baseline['metrics']['avg_speed_kmh']['median']
    if not latest:
        advice=message('Start with a comfortable ride and record it here.');reason='no_records'
    elif reference_age is not None and reference_age>CONFIG['stale_days']:
        advice=message('The latest ride is dated {date}. Record a current ride at your usual comfortable effort before using this historical reference.',date=latest['date']);reason='stale_reference'
    elif baseline['insufficient']:
        advice=message('Only {count} rides support this reference. Keep the next ride at your usual comfortable effort, no longer than the latest {minutes} min, and record another comparison.',count=len(pool),minutes=latest['duration_min']);reason='small_sample'
    elif above_week:
        advice=message('This week has {minutes} recorded min, above each of the {count} prior weeks. Next ride, keep your usual effort and about {typical} min rather than adding both speed and time.',minutes=week['minutes'],count=len(prior_weeks),typical=typical);reason='volume_above_reference'
    elif hr['sufficient']:
        advice=message('Comparable-route HR differs by {delta} bpm. Next ride, repeat a familiar route for about {minutes} min at your usual comfortable effort; check conditions rather than chasing speed.',delta=hr['delta_bpm'],minutes=typical);reason='repeat_comparable_route'
    elif speed_change is not None and (recent_speed['recent']['median']<recent_speed['prior']['q1'] or recent_speed['recent']['median']>recent_speed['prior']['q3']):
        advice=message('Recent speed is {speed} km/h, outside your usual range. Next ride, aim for your typical {minutes} min at a comfortable effort.',speed=recent_speed['recent']['median'],minutes=typical);reason='speed_outside_reference'
    else:
        advice=message('Your typical ride lasts {minutes} min; recorded speed is {speed} km/h. Repeat a familiar ride near this duration at a comfortable effort, without increasing duration and effort together.',minutes=typical,speed=typical_speed);reason='repeat_reference'
    return {'version': 1, 'config': CONFIG, 'cutoff_utc': cutoff.isoformat(), 'mode': analysis['mode'],
            'valid_count': len(records), 'excluded_invalid_count': len(analysis['workouts']) - len(records),
            'excluded_future_count': analysis['excluded_future_count'], 'freshness_days': freshness,
            'stale': freshness is not None and freshness > CONFIG['stale_days'],
            'reference_age_days': reference_age, 'baseline': baseline, 'performance': performance,
            'heart_rate_speed': hr, 'volume': volume, 'single_session': latest if len(records) <= 2 else None,
            'speed_trend':[{'date':w['date'],'speed':w['avg_speed_kmh'],'hr':w['hr_mean']} for w in pool],
            'latest_comparison': latest.get('relative_analysis') if latest else None,
            'findings': findings[:3], 'recommendation': {'reason': reason, 'message': advice,
            'context': 'historical' if analysis['mode'] in ('demo', 'replay') else 'current'}}
