"""Chronological analysis with explicit replay cutoffs and no future observations."""
from datetime import datetime, timezone, timedelta, time
from statistics import median
from math import isfinite

REFERENCE_DAYS = 90


def instant(value):
    parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)


def observed_at(workout):
    # Sensor-backed summaries are available only after their last real sample.
    # Manual records have only a reported timestamp; do not invent a sensor end.
    return instant(workout.get('end_utc') or workout['start_utc'])


def med(records, field):
    values = [float(w[field]) for w in records if w.get(field) is not None]
    return round(median(values), 3) if values else None


def analyze(workouts, *, as_of=None, now=None):
    now = now or datetime.now(timezone.utc)
    records = sorted(workouts, key=lambda w: (instant(w['start_utc']), str(w['workout_id'])))
    has_manual = any(w.get('source') == 'manual' for w in records)
    if as_of:
        cutoff = (datetime.combine(datetime.fromisoformat(as_of).date(), time.max, timezone.utc)
                  if len(as_of) == 10 else instant(as_of))
        mode = 'replay'
    elif has_manual:
        cutoff, mode = now, 'live'
    else:
        eligible=[w for w in records if not w.get('demo_date_shift') or observed_at(w)<=now]
        cutoff, mode = (max(observed_at(w) for w in eligible) if eligible else now), ('demo' if records else 'live')
    available = [dict(w) for w in records if observed_at(w) <= cutoff]
    for row in available:
        for field in ('hr_mean', 'avg_speed_kmh'):
            try:
                value = float(row.get(field))
                row[field] = value if isfinite(value) and value > 0 else None
            except (ValueError, TypeError):
                row[field] = None
    window_start = datetime.combine(cutoff.date() - timedelta(days=6), time.min, timezone.utc)
    window = [w for w in available if instant(w['start_utc']) >= window_start]
    baseline = {'heart_rate': med(available, 'hr_mean'), 'avg_speed_kmh': med(available, 'avg_speed_kmh'),
                'duration_min': med(available, 'duration_min'), 'sample_count': len(available),
                'hr_sample_count': sum(w.get('hr_mean') is not None for w in available)}
    for index, workout in enumerate(available):
        # A workout's own comparison never sees workouts later than that workout.
        previous = [w for w in available[:index] if instant(w['start_utc']) < instant(workout['start_utc']) and observed_at(w)<=instant(workout['start_utc']) and instant(workout['start_utc'])-instant(w['start_utc'])<=timedelta(days=REFERENCE_DAYS)]
        hr, speed = med(previous, 'hr_mean'), med(previous, 'avg_speed_kmh')
        workout['relative_analysis'] = {
            'baseline_sessions': len(previous), 'prior_median_hr': hr, 'prior_median_speed': speed,
            'hr_delta_bpm': round(workout['hr_mean'] - hr, 2) if hr is not None and workout.get('hr_mean') is not None else None,
            'speed_ratio': round(workout['avg_speed_kmh'] / speed, 3) if speed and workout.get('avg_speed_kmh') else None,
            'method': 'descriptive within-profile comparison; not calibrated physiological intensity zones',
        }
    months = {}
    for workout in available:
        key = workout['date'][:7]
        group = months.setdefault(key, {'month': key, 'sessions': 0, 'minutes': 0.0})
        group['sessions'] += 1
        group['minutes'] += workout['duration_min']
    month_groups = [{**months[key], 'minutes': round(months[key]['minutes'], 2)} for key in sorted(months, reverse=True)]
    latest = instant(available[-1]['start_utc']) if available else None
    return {'mode': mode, 'cutoff': cutoff, 'window_start': window_start, 'workouts': available, 'window': window,
            'baseline': baseline, 'months': month_groups, 'excluded_future_count': len(records) - len(available),
            'freshness_days': (now.date() - latest.date()).days if latest else None}
