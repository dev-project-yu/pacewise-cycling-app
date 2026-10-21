"""Read-only verification of the imported snapshot against source CSV identity/dates."""
import csv,json,sqlite3,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.cycling_store import SEED_PATH
from app.profile_analysis import instant
seed=json.loads(SEED_PATH.read_text());source=Path(seed['source_dir'])
expected={(str(p['source_user_id']),str(w['source_workout_id'])):w for p in seed['profiles'] for w in p['workouts']}
matched=set()
with (source/'all_bike_workouts.csv').open(encoding='utf-8-sig') as f:
 for row in csv.DictReader(f):
  identity=(row['user_id'],row['workout_id'])
  if identity not in expected:continue
  assert identity not in matched,'Duplicate source CSV identity'
  p=expected[identity]['payload'];original=p.get('date_shift_original',p)
  assert row['date']==original['date'],'Original source date changed'
  assert instant(row['start_utc'])==instant(original['start_utc']),'Original source timestamp changed'
  if p.get('demo_date_shift'):
   from scripts.shift_bike_dates_final import shifted_iso
   years=p['demo_date_shift']['offset_years']
   assert shifted_iso(original['date'],years)==p['date']
   assert instant(shifted_iso(original['start_utc'],years))==instant(p['start_utc'])
  matched.add(identity)
assert len(matched)==len(expected),'Missing source identities'
with sqlite3.connect(ROOT/'data/pacewise.db') as c:
 assert c.execute('SELECT count(*) FROM cycling_workouts').fetchone()[0]==len(expected)
 for p in seed['profiles']:
  assert c.execute('SELECT source_user_id FROM cycling_profiles WHERE profile_key=?',(p['profile_key'],)).fetchone()[0]==str(p['source_user_id'])
  for row in p['workouts']:
   payload=row['payload'];series=row['series'];ts=series['timestamp']
   assert instant(payload['start_utc']).timestamp()==ts[0]
   assert instant(payload['end_utc']).timestamp()==ts[-1]
   assert all(a<b for a,b in zip(ts,ts[1:]));assert all(len(v)==len(ts) for v in series.values())
   assert {'latitude','longitude'}.isdisjoint(series)
   assert payload['elapsed_duration_min']>=payload['effective_duration_min']
   assert payload['distance_km'] is None or payload['distance_km']>0
   assert payload['moving_duration_min'] is None or payload['moving_duration_min']<=payload['effective_duration_min']
print(json.dumps({'verified_profiles':len(seed['profiles']),'source_matched_rides':len(matched),'source_identities_and_original_dates':'unchanged','demo_dates_shifted':bool(seed.get('demo_date_shift')),'sequences_and_duration':'passed'},ensure_ascii=False))
