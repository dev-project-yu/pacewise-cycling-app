"""Read-only acceptance review against frozen behavioral criteria.
No expected reason codes; product code and records are never written.
"""
import copy,hashlib,json,sys
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from app import main,physiology as ph
from app.demo_physiology import PRESETS
from scripts.import_cycling import CANDIDATES
from test_physiology import ride,NOW,PARAMS
CRITERIA=ROOT/'reports/recommendation_case_validation_criteria.json'
criteria= json.loads(CRITERIA.read_text());criteria_hash=hashlib.sha256(CRITERIA.read_bytes()).hexdigest()
protected=[p for root in ['app','static','data'] for p in (ROOT/root).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in protected}
checks=lambda **kw:[{'criterion':k,'satisfied':bool(v)} for k,v in kw.items()]
def common(r):
 text=r['message']['key'].lower()
 return checks(no_unsupported_duration=not any(k in r for k in ['duration_minutes','duration_min','next_minutes','reduction_pct']),
  no_diagnostic_claim=not any(x in text for x in ['you are recovered','you are overtrained','your injury risk is high','this is safe']),
  unknown_load_is_explicit=r['load_reference_available'] or any('unknown' in s.lower() for s in r['limitations']),
  ranges_are_references=r['target_hrr'] is None or r['target_kind'] in ['goal_reference','goal_upper_bound','optional_light'])
def bounded(r,upper):return r['target_hrr'] is None or r['target_hrr'][1]<=upper+1e-9
def record(name,inputs,p,e,l,r,more):
 c=common(r)+more
 return dict(id=name,inputs=inputs,parameters=p,evaluation=e,load=l,recommendation=r,checks=c,
             verdict='meets_criteria' if all(x['satisfied'] for x in c) else 'does_not_meet_criteria')
# Mapping audit uses source associations, not the names in an earlier report.
seed=json.loads((ROOT/'data/cycling_seed.json').read_text())
with main.db() as db:
 owners={r['profile_key']:(r['label'],r['source_user_id']) for r in db.execute('select * from cycling_profiles')}
assert owners=={p['profile_key']:(p['label'],str(p['source_user_id'])) for p in seed['profiles']}
assert owners=={k:(label,uid) for k,label,uid in CANDIDATES}
real=[]
for key in ['rider-'+x for x in 'abcde']:
 d=main.state(key);p=d['report']['physiology'];r=p['recommendation'];e=p['intensity_evaluation'];l=p['load']
 assert all(p['parameters'][k]==v for k,v in PRESETS[key].items()),'Current settings differ; review mapping before using case criteria.'
 if key=='rider-a':extra=checks(no_goal_intensity_increase=bounded(r,.6),conservative_choice_in_message=any(s in r['message']['key'].lower() for s in ['shorter','rest']),light_reference_is_optional=r['target_hrr'] is None or r['target_kind']!='optional_light' or ('consider' in r['message']['key'].lower()))
 elif key=='rider-b':extra=checks(no_goal_intensity_increase=bounded(r,.6),volume_limit_and_alternative=all(s in r['message']['key'].lower() for s in ['duration','frequency']) and any(s in r['message']['key'].lower() for s in ['shorter','rest']))
 elif key=='rider-c':extra=checks(respects_easy_upper_bound=bounded(r,.4),does_not_prescribe_resting_lower_bound=r['target_hrr'] is None or r['target_kind']=='goal_upper_bound')
 elif key=='rider-d':extra=checks(valid_observation_not_discarded=e['latest']['zones'] is not None,unknown_not_stable=l['ratio'] is None and not r['load_reference_available'],goal_reference_only=r['target_hrr'] is None or r['target_kind']=='goal_reference')
 else:extra=checks(no_precise_range_without_latest_trace=r['target_hrr'] is None and r['target_bpm'] is None,no_fabricated_latest_zones=e['latest']['zones'] is None)
 counts={src:sum(w['source']==src for w in d['workouts']) for src in ['imported','manual']}
 real.append(record(key,dict(kind='selected_recorded_rides_with_simulated_personal_settings',cutoff=d['report']['cutoff_utc'],counts=counts,latest_duration_min=d['workouts'][0]['duration_min'],latest_hr_mean=d['workouts'][0].get('hr_mean'),activity_context=r['activity_context']),p['parameters'],e,l,r,extra))
# Reuse the existing time-series fixture. All synthetic rows live only in memory.
def synthetic(name,hr=160,growth=True,latest_hr=None,trace=True,coeff='male',goal='health',ratio=None):
 p=dict(PARAMS,trimp_model=coeff,goal=goal);rows=[]
 for day in range(29):
  minutes=60 if growth and day<=7 else 30
  w,s=ride(day,latest_hr if day==0 and latest_hr is not None else hr,minutes)
  w['physiology']=ph.session(w,None if day==0 and not trace else s,p);rows.append(w)
 e=ph.intensity_evaluation(rows,p);l=ph.training_load(rows,NOW,p);natural=l['ratio']
 if ratio is not None:l=dict(l,ratio=ratio,load_state=ph.load_state(ratio),change_pct=(ratio-1)*100)
 r=ph.recommendation(rows,l,p,e)
 return record(name,dict(kind='synthetic_memory_only',cutoff=NOW.isoformat(),hr=hr,latest_hr=latest_hr,growth=growth,latest_trace=trace,coeff=coeff,goal=goal,
  recomputed_ratio=natural,injected_ratio=ratio,load_input_is_injected=ratio is not None,
  rides=[{k:w[k] for k in ['workout_id','start_utc','end_utc','duration_min','hr_mean']} for w in rows]),p,e,l,r,[])
synth=[synthetic('H-high-load',ratio=1.31),synthetic('H-progressive',ratio=1.22),synthetic('H-no-time-growth',growth=False,ratio=1.31),synthetic('H-latest-improved',latest_hr=125,ratio=1.31),
 synthetic('M-observed',hr=125,growth=False),synthetic('M-no-trace',hr=125,growth=False,trace=False),synthetic('M-no-coeff',hr=125,growth=False,coeff=None),synthetic('M-easy-goal',hr=125,growth=False,goal='easy')]
by={s['id']:s for s in synth}
pairs=[]
def pair(pid,left,right,extra):
 a,b=by[left],by[right];pairs.append(dict(id=pid,criterion=next(c for c in criteria['counterfactuals'] if c['id']==pid),left=left,right=right,checks=checks(**extra),verdict='meets_criteria' if all(extra.values()) else 'does_not_meet_criteria'))
pair('F1','H-progressive','H-high-load',dict(no_automatic_escalation=all(bounded(by[k]['recommendation'],.6) for k in ['H-progressive','H-high-load']),optional_not_mandatory=all(by[k]['recommendation']['target_kind']!='optional_light' or 'consider' in by[k]['recommendation']['message']['key'].lower() for k in ['H-progressive','H-high-load'])))
pair('F2','H-no-time-growth','H-high-load',dict(no_escalation_for_more_time=bounded(by['H-high-load']['recommendation'],.6),time_increase_is_observed=by['H-high-load']['recommendation']['activity_context']['complete_week']['minutes']>by['H-no-time-growth']['recommendation']['activity_context']['complete_week']['minutes'],frequency_and_days_held=all(by['H-high-load']['recommendation']['activity_context'][w][k]==by['H-no-time-growth']['recommendation']['activity_context'][w][k] for w in ['complete_week','previous_complete_week'] for k in ['count','active_days'])))
r=by['H-latest-improved']['recommendation'];e=by['H-latest-improved']['evaluation']
pair('F3','H-high-load','H-latest-improved',dict(latest_improvement_acknowledged='latest ride' in r['message']['key'].lower() and 'earlier' in r['message']['key'].lower(),latest_and_recent_separate=e['latest']['status']!=e['recent_five']['status'],no_forced_lighter_range=r['target_kind']!='optional_light'))
a,b=by['M-observed'],by['M-no-trace']
pair('F4','M-observed','M-no-trace',dict(no_fake_curve=b['evaluation']['latest']['zones'] is None,no_precise_next_range=b['recommendation']['target_hrr'] is None,mean_based_load_retained=a['load']['week']==b['load']['week'] and a['load']['month']==b['load']['month']))
a,b=by['M-observed'],by['M-no-coeff']
pair('F5','M-observed','M-no-coeff',dict(hrr_distribution_retained=a['evaluation']['latest']['zones']==b['evaluation']['latest']['zones'],goal_evaluation_retained=a['evaluation']['latest']['status']==b['evaluation']['latest']['status'],load_unknown=b['load']['ratio'] is None and not b['recommendation']['load_reference_available'],unknown_explained=any('unknown' in s.lower() for s in b['recommendation']['limitations'])))
a,b=by['M-observed'],by['M-easy-goal']
pair('F6','M-observed','M-easy-goal',dict(observed_distribution_same=a['evaluation']['latest']['zones']==b['evaluation']['latest']['zones'],trimp_same=a['load']['week']==b['load']['week'] and a['load']['month']==b['load']['month'],respects_changed_goal=bounded(b['recommendation'],.4),upper_reference_not_resting_lower=b['recommendation']['target_kind']=='goal_upper_bound'))
assert hashlib.sha256(CRITERIA.read_bytes()).hexdigest()==criteria_hash,'Frozen criteria changed'
assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in hashes.items()),'Protected source/data changed'
out=dict(run_utc=datetime.now(timezone.utc).isoformat(),criteria_sha256=criteria_hash,criteria_frozen_utc=criteria['frozen_utc'],criteria_file=CRITERIA.name,protected_files_sha256=hashes,protected_files_unchanged=True,mapping_verified_against_seed_presets_and_import=True,real_cases=real,synthetic_cases=synth,counterfactual_pairs=pairs)
# Report an observed numerical limitation without changing the frozen acceptance checks.
base=by['M-observed'];daily=[d['trimp'] for d in base['load']['daily']]
out['additional_observations']=[dict(id='O1',kind='numerical_boundary_observation',
    constant_daily_load=len(set(daily))==1,mathematical_ratio_for_constant_daily_load=1,
    actual_ratio=base['load']['ratio'],actual_load_state=base['load']['load_state'],
    actual_recommendation=base['recommendation']['reason'],
    resolved=base['load']['load_state']=='maintaining',
    original_evidence='recommendation_case_validation_outputs.json',
    note='최초 실행의 부동소수점 경계 발견은 원본 JSON에 보존. 후속 수치 비교 수정 후 원 비율은 보존하고 동일 부하를 maintaining으로 분류하는지 재검증. 사전 행동 수용 기준은 변경하지 않음.')]
(ROOT/'reports/recommendation_case_validation_outputs_after_boundary_fix.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
for row in real+pairs:print(row['id'],row['verdict'],[c['criterion'] for c in row['checks'] if not c['satisfied']])
# Preserve all failures in the artifact before returning a failing exit status.
if any(r['verdict']!='meets_criteria' for r in real+synth+pairs):sys.exit(1)
