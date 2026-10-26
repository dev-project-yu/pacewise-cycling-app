"""Private stable source identifiers; public rider aliases; no raw GPS in APIs."""
import json,sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SEED_PATH=ROOT/'data/cycling_seed.json'
PRIVATE_KEYS={'source_user_id','source_workout_id','latitude','longitude','url','route_key','source_file','source_dir','selection','date_shift_original'}

def public(value):
    if isinstance(value,dict):return {k:public(v) for k,v in value.items() if k not in PRIVATE_KEYS}
    if isinstance(value,list):return [public(v) for v in value]
    return value

def initialize(c,seed=None):
    c.execute("CREATE TABLE IF NOT EXISTS physiology_profiles(profile_key TEXT PRIMARY KEY, payload_json TEXT NOT NULL, updated_at TEXT NOT NULL)")
    c.execute('''CREATE TABLE IF NOT EXISTS cycling_profiles(profile_key TEXT PRIMARY KEY,label TEXT NOT NULL,source_user_id TEXT NOT NULL UNIQUE,selection_json TEXT NOT NULL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS cycling_workouts(profile_key TEXT NOT NULL,source_workout_id TEXT NOT NULL,public_id TEXT NOT NULL UNIQUE,start_utc TEXT NOT NULL,payload_json TEXT NOT NULL,sensor_json TEXT NOT NULL,PRIMARY KEY(profile_key,source_workout_id))''')
    c.execute('CREATE INDEX IF NOT EXISTS cycling_time ON cycling_workouts(profile_key,start_utc)')
    c.execute('''CREATE TABLE IF NOT EXISTS workouts(id INTEGER PRIMARY KEY AUTOINCREMENT,created_at TEXT NOT NULL,activity TEXT NOT NULL DEFAULT 'cycling',minutes REAL NOT NULL,rpe INTEGER,talk TEXT,note TEXT NOT NULL DEFAULT '',intensity TEXT NOT NULL DEFAULT 'unknown',conflict INTEGER NOT NULL DEFAULT 0,profile_id TEXT NOT NULL DEFAULT 'mine')''')
    schema=c.execute("SELECT sql FROM sqlite_master WHERE name='workouts'").fetchone()[0]
    if 'rpe INTEGER NOT NULL' in schema or 'talk TEXT NOT NULL' in schema:
        c.execute(schema.replace('CREATE TABLE workouts','CREATE TABLE workouts_nullable',1).replace('rpe INTEGER NOT NULL','rpe INTEGER').replace('talk TEXT NOT NULL','talk TEXT'))
        c.execute('INSERT INTO workouts_nullable SELECT * FROM workouts')
        c.execute('DROP TABLE workouts');c.execute('ALTER TABLE workouts_nullable RENAME TO workouts')
    columns={r[1] for r in c.execute('pragma table_info(workouts)')}
    for field,kind in {'profile_id':"TEXT NOT NULL DEFAULT 'mine'",'distance_km':'REAL','avg_speed_kmh':'REAL','hr_mean':'REAL','hr_max_observed':'REAL','hr_std':'REAL','altitude_gain_m':'REAL','workout_type':'TEXT','elapsed_duration_min':'REAL','effective_duration_min':'REAL','moving_duration_min':'REAL','speed_source':'TEXT'}.items():
        if field not in columns:c.execute(f'ALTER TABLE workouts ADD COLUMN {field} {kind}')
    # Do not resynchronise on every request/start. Explicit imports perform idempotent UPSERT.
    if seed is None:
        if c.execute('SELECT count(*) FROM cycling_profiles').fetchone()[0] or not SEED_PATH.exists():return
        seed=json.loads(SEED_PATH.read_text())
    for profile in seed['profiles']:
        key=profile['profile_key']
        owner=c.execute('SELECT source_user_id FROM cycling_profiles WHERE profile_key=?',(key,)).fetchone()
        if owner and str(owner[0])!=str(profile['source_user_id']):raise ValueError('Refusing to replace a rider with a different source account')
        c.execute('''INSERT INTO cycling_profiles VALUES(?,?,?,?) ON CONFLICT(profile_key) DO UPDATE SET label=excluded.label,source_user_id=excluded.source_user_id,selection_json=excluded.selection_json''',(key,profile['label'],profile['source_user_id'],json.dumps(profile['audit'])))
        for row in profile['workouts']:
            p=row['payload']
            c.execute('''INSERT INTO cycling_workouts VALUES(?,?,?,?,?,?) ON CONFLICT(profile_key,source_workout_id) DO UPDATE SET public_id=excluded.public_id,start_utc=excluded.start_utc,payload_json=excluded.payload_json,sensor_json=excluded.sensor_json''',(key,row['source_workout_id'],p['workout_id'],p['start_utc'],json.dumps(p),json.dumps(row['series'])))

def profiles(c):
    return [dict(r) for r in c.execute('SELECT profile_key,label FROM cycling_profiles ORDER BY profile_key')]

def imported(c,key):
    return [json.loads(r[0]) for r in c.execute('SELECT payload_json FROM cycling_workouts WHERE profile_key=? ORDER BY start_utc',(key,))]
