"""Pacewise cycling-only API; legacy running rows remain archived in SQLite."""
import csv,io,json,os,sqlite3
from pathlib import Path
from datetime import datetime,timezone
from contextlib import contextmanager
from typing import Literal,Optional
from fastapi import FastAPI,HTTPException
from fastapi.responses import FileResponse,Response
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel,Field,ConfigDict,model_validator
from datetime import date
from app import physiology
from app.demo_physiology import initialize_demo_parameters
from app.cycling_store import initialize,profiles,imported,public
from app.profile_analysis import analyze,instant
from app.personal_report import build_report
from app.cycling_quality import QUALITY
ROOT=Path(__file__).resolve().parents[1]
DB_PATH=Path(os.getenv('PACEWISE_DB',str(ROOT/'data/pacewise.db')))
app=FastAPI(title='Pacewise Cycling API',version='3.0.0')
app.add_middleware(CORSMiddleware,allow_origins=['https://localhost','http://localhost','capacitor://localhost'],allow_methods=['GET','POST','DELETE'],allow_headers=['Content-Type'])
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')

@contextmanager
def db():
    DB_PATH.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB_PATH,timeout=10);c.row_factory=sqlite3.Row
    try:yield c;c.commit()
    finally:c.close()

@app.on_event('startup')
def init_db():
    with db() as c:
        initialize(c)
        initialize_demo_parameters(c)

def check_profile(key):
    if key=='mine':return 'My rides'
    with db() as c:row=c.execute('SELECT label FROM cycling_profiles WHERE profile_key=?',(key,)).fetchone()
    if not row:raise HTTPException(404,'Cycling profile not found')
    return row[0]

class PhysiologyIn(BaseModel):
    model_config=ConfigDict(extra='forbid')
    hr_max:Optional[float]=Field(default=None,ge=60,le=240,allow_inf_nan=False)
    hr_rest:Optional[float]=Field(default=None,ge=25,le=120,allow_inf_nan=False)
    hr_max_source:Optional[Literal['measured','estimated','manual','simulated']]=None
    hr_rest_source:Optional[Literal['measured','estimated','manual','simulated']]=None
    experience:Literal['not_set','beginner','regular','experienced']='not_set'
    is_simulated:bool=False
    goal:Literal['health','endurance','easy']='health'
    trimp_model:Optional[Literal['male','female']]=None
    log_complete:bool=False
    history_start:Optional[date]=None

    @model_validator(mode='after')
    def validate_parameters(self):
        if self.hr_max is not None and self.hr_rest is not None and self.hr_max<=self.hr_rest:
            raise ValueError('HRmax must exceed HRrest')
        for field in ('hr_max','hr_rest'):
            if getattr(self,field) is not None and getattr(self,field+'_source') is None:
                raise ValueError('Heart rate parameter source is required')
        if 'simulated' in (self.hr_max_source,self.hr_rest_source) and not self.is_simulated:
            raise ValueError('Simulated sources require a simulation label')
        if self.log_complete and self.history_start is None:
            raise ValueError('Complete log requires a start date')
        if self.history_start and self.history_start>datetime.now(timezone.utc).date():
            raise ValueError('History start cannot be in the future')
        return self

def physiology_parameters(key):
    with db() as c:row=c.execute('SELECT payload_json FROM physiology_profiles WHERE profile_key=?',(key,)).fetchone()
    return {**physiology.DEFAULT,**({k:v for k,v in json.loads(row[0]).items() if k!='simulation_note'} if row else {})}

@app.get('/api/profiles/{profile_id}/physiology')
def get_physiology(profile_id:str):
    check_profile(profile_id)
    return physiology_parameters(profile_id)

@app.post('/api/profiles/{profile_id}/physiology')
def save_physiology(profile_id:str,payload:PhysiologyIn):
    check_profile(profile_id)
    data=payload.model_dump(mode='json')
    with db() as c:c.execute('INSERT INTO physiology_profiles VALUES(?,?,?) ON CONFLICT(profile_key) DO UPDATE SET payload_json=excluded.payload_json,updated_at=excluded.updated_at',(profile_id,json.dumps(data),datetime.now(timezone.utc).isoformat()))
    return data

class WorkoutIn(BaseModel):
    model_config=ConfigDict(extra='forbid')
    activity:Literal['cycling']='cycling'
    duration_min:float=Field(gt=0,le=1440,allow_inf_nan=False)
    elapsed_duration_min:Optional[float]=Field(default=None,gt=0,le=1440,allow_inf_nan=False)
    moving_duration_min:Optional[float]=Field(default=None,ge=0,le=1440,allow_inf_nan=False)
    distance_km:Optional[float]=Field(default=None,gt=0,allow_inf_nan=False)
    hr_mean:Optional[float]=Field(default=None,ge=QUALITY['hr_bounds'][0],le=QUALITY['hr_bounds'][1],allow_inf_nan=False)
    hr_max_observed:Optional[float]=Field(default=None,ge=QUALITY['hr_bounds'][0],le=QUALITY['hr_bounds'][1],allow_inf_nan=False)
    hr_std:Optional[float]=Field(default=None,ge=0,allow_inf_nan=False)
    altitude_gain_m:Optional[float]=Field(default=None,ge=0,allow_inf_nan=False)
    note:str=Field(default='',max_length=240)
    start_utc:Optional[str]=None

def get_workouts(profile_id='mine'):
    with db() as c:rows=[dict(r) for r in c.execute("SELECT * FROM workouts WHERE activity='cycling' AND profile_id=? ORDER BY created_at DESC,id DESC",(profile_id,))]
    for w in rows:
        for field in ['rpe','talk','conflict','workout_type','pace_min_km']:w.pop(field,None)
        w.update(source='manual',workout_id=f"manual:{w['id']}",date=instant(w['created_at']).date().isoformat(),start_utc=w['created_at'],duration_min=float(w['minutes']),activity='cycling',intensity='unknown',route_key=None,
                 speed_source=w.get('speed_source') or 'manual_distance_time',speed_confidence='self_reported',quality={'source':'user_entered'})
        w['elapsed_duration_min']=w.get('elapsed_duration_min') or w['duration_min']
        w['effective_duration_min']=w.get('effective_duration_min') or w['duration_min']
    return rows

def profile_workouts(key):
    with db() as c:rows=imported(c,key)
    return rows+get_workouts(key)

def state(key='mine',as_of=None):
    label=check_profile(key)
    source_rows=profile_workouts(key);shifted=any(w.get('demo_date_shift') for w in source_rows)
    try:a=analyze(source_rows,as_of=as_of)
    except (ValueError,OverflowError):raise HTTPException(422,'Invalid analysis cutoff')
    params=physiology_parameters(key)
    with db() as c:
        sensors={r['public_id']:json.loads(r['sensor_json']) for r in c.execute('SELECT public_id,sensor_json FROM cycling_workouts WHERE profile_key=?',(key,))} if physiology.parameters_valid(params) else {}
    for w in a['workouts']:w['physiology']=physiology.session(w,sensors.get(w['workout_id']),params)
    load_report=physiology.training_load(a['workouts'],a['cutoff'],params)
    report=build_report(a)
    evaluation=physiology.intensity_evaluation(a['workouts'],params)
    report['physiology']={'parameters':params,'load':load_report,'intensity_evaluation':evaluation,'recommendation':physiology.recommendation(a['workouts'],load_report,params,evaluation)}
    report['demo_dates_are_simulated']=shifted;week=a['window'];history=list(reversed(a['workouts']))
    known=[w['distance_km'] for w in week if w.get('distance_km') is not None]
    insight={'title':'Cycling observations','description':report['findings'][0]['key'].format(**{k:('—' if v is None else round(v,1) if isinstance(v,(int,float)) else v) for k,v in report['findings'][0]['params'].items()}),'evidence':{'baseline_sessions':a['baseline']['sample_count']},'tag':'Historical demo data' if a['mode']!='live' else 'Current cycling records'}
    return public({'user_id':key,'profile_id':key,'label':label,'anchor_date':a['cutoff'].date().isoformat(),'read_only':False,
      'analysis':{'mode':a['mode'],'cutoff_utc':a['cutoff'].isoformat(),'window_start_utc':a['window_start'].isoformat(),'timezone':'UTC','excluded_future_count':a['excluded_future_count'],'freshness_days':a['freshness_days'],'demo_dates_are_simulated':shifted},
      'baseline':a['baseline'],'months':a['months'],'report':report,'insight':insight,
      'summary':{'total_sessions':len(history),'weekly_sessions':len(week),'weekly_minutes':sum(w['duration_min'] for w in week),
                 'elapsed_minutes':sum(w.get('elapsed_duration_min') or w['duration_min'] for w in week),'distance_km':sum(known) if known else None,'distance_sessions':len(known)},
      'workouts':history,'trend':a['workouts'],'data_note':'Demo dates shifted.' if shifted else 'Historical demo data; original dates. GPS locations and source identifiers are private.'})

@app.get('/')
def index():return FileResponse(ROOT/'static/index.html')
@app.get('/api/health')
def health():return {'status':'ok','sport':'cycling'}
@app.get('/api/reference')
def reference():
    return {'dataset':'Endomondo cycling history','source_url':'https://cseweb.ucsd.edu/~jmcauley/datasets/fitrec.html','warning':'Historical demo data. GPS-derived speed is approximate; no FTP, lactate threshold, power or fatigue inference.','groups':{}}
@app.get('/api/demo/users')
def demo_users():
    with db() as c:items=profiles(c)
    result=[]
    for p in items:
        stored=profile_workouts(p['profile_key']);rows=analyze(stored)['workouts'];dates=[w['date'] for w in rows]
        result.append({'user_id':p['profile_key'],'label':p['label'],'workouts':len(rows),'stored_workouts':len(stored),'start':min(dates) if dates else None,'end':max(dates) if dates else None})
    return {'items':result,'provenance':'Anonymous historical demo riders; shifted dates are marked per profile.'}
@app.get('/api/workouts')
def list_workouts():return {'items':state()['workouts']}
@app.get('/api/summary')
def summary():
    d=state();return {**d['summary'],'baseline':d['baseline'],'report':d['report'],'insight':d['insight']}
@app.get('/api/demo/users/{user_id}')
def demo_user(user_id:str,as_of:Optional[str]=None):return state(user_id,as_of)
@app.get('/api/report')
def personal_report(profile_id:str='mine',as_of:Optional[str]=None):return state(profile_id,as_of)['report']

def save_workout(payload,profile_id='mine'):
    check_profile(profile_id);now=datetime.now(timezone.utc)
    try:
        if payload.start_utc and datetime.fromisoformat(payload.start_utc.replace('Z','+00:00')).tzinfo is None:raise ValueError()
        occurred=instant(payload.start_utc) if payload.start_utc else now
    except (ValueError,OverflowError):raise HTTPException(422,'Invalid workout timestamp')
    if occurred>now:raise HTTPException(422,'A real workout cannot be in the future')
    if payload.hr_mean is not None and payload.hr_max_observed is not None and payload.hr_mean>payload.hr_max_observed:raise HTTPException(422,'Average heart rate cannot exceed maximum observed heart rate')
    elapsed=payload.elapsed_duration_min if payload.elapsed_duration_min is not None else payload.duration_min
    if elapsed<payload.duration_min or (payload.moving_duration_min is not None and payload.moving_duration_min>payload.duration_min):raise HTTPException(422,'Moving time must not exceed effective time; effective time must not exceed elapsed time.')
    if payload.distance_km and 60*payload.distance_km/payload.duration_min>QUALITY['maximum_speed_kmh']:raise HTTPException(422,'Calculated speed exceeds the cycling data quality limit of 100 km/h.')
    values=payload.model_dump(exclude={'start_utc','duration_min'})
    values.update(created_at=occurred.isoformat(),minutes=payload.duration_min,effective_duration_min=payload.duration_min,elapsed_duration_min=elapsed,profile_id=profile_id,intensity='unknown',conflict=0,speed_source='manual_distance_time',avg_speed_kmh=60*payload.distance_km/payload.duration_min if payload.distance_km else None)
    with db() as c:
        result=c.execute(f"INSERT INTO workouts ({','.join(values)}) VALUES ({','.join('?' for _ in values)})",tuple(values.values()));record_id=result.lastrowid
    updated=state(profile_id)
    return {**next(w for w in updated['workouts'] if w.get('id')==record_id),'report':updated['report'],'guidance':updated['insight']}
@app.post('/api/workouts',status_code=201)
def add_workout(payload:WorkoutIn):return save_workout(payload)
@app.post('/api/demo/users/{user_id}/workouts',status_code=201)
def add_profile_workout(user_id:str,payload:WorkoutIn):return save_workout(payload,user_id)

def delete_record(workout_id,profile_id):
    check_profile(profile_id)
    with db() as c:result=c.execute("DELETE FROM workouts WHERE id=? AND activity='cycling' AND profile_id=?",(workout_id,profile_id))
    if not result.rowcount:raise HTTPException(404,'Workout not found')
    return {'deleted':workout_id}
@app.delete('/api/workouts/{workout_id}')
def delete_workout(workout_id:int):return delete_record(workout_id,'mine')
@app.delete('/api/demo/users/{user_id}/workouts/{record_id}')
def delete_profile_workout(user_id:str,record_id:int):return delete_record(record_id,user_id)
@app.get('/api/demo/workouts/{workout_id}/sensor')
def demo_sensor(workout_id:str):
    with db() as c:row=c.execute('SELECT sensor_json FROM cycling_workouts WHERE public_id=?',(workout_id,)).fetchone()
    if not row:raise HTTPException(404,'Sensor series not available for this workout')
    return {'workout_id':workout_id,'series':json.loads(row[0]),'note':'Recorded HR, speed source as shown in details, relative altitude. No coordinates.'}
@app.get('/api/export')
def export_records(profile_id:str='mine'):
    d=state(profile_id);fields=['date','start_utc','end_utc','activity','duration_min','elapsed_duration_min','moving_duration_min','distance_km','avg_speed_kmh','hr_mean','hr_max_observed','altitude_gain_m','speed_source','note'];stream=io.StringIO();writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
    for w in d['workouts']:
        row={k:('' if w.get(k) is None else w[k]) for k in fields}
        # Avoid spreadsheet formula execution in user notes.
        if str(row['note']).startswith(('=','+','-','@')):row['note']="'"+str(row['note'])
        writer.writerow(row)
    return Response('\ufeff'+stream.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="pacewise-cycling.csv"'})
