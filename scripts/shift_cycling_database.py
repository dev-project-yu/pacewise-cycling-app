"""Apply the supplied calendar-year policy to imported SQLite rides only."""
import argparse,copy,hashlib,json,sqlite3,sys,shutil
from pathlib import Path
from datetime import date,datetime,timedelta,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.shift_bike_dates_final import shifted_iso,shifted_ts
DATE_FIELDS=('date','start_utc','end_utc','start_date','end_date')
POLICY='per_user_integer_year_shift_then_drop_future_workouts'

def transform(payload,series,years,cutoff):
    if payload.get('demo_date_shift'):raise ValueError('Already shifted; refusing a second shift')
    try:
        if date.fromisoformat(shifted_iso(payload['date'],years)[:10])>cutoff:return None,'future_start_date'
        p=copy.deepcopy(payload);s=copy.deepcopy(series)
        original={field:p[field] for field in DATE_FIELDS if field in p}
        for field in DATE_FIELDS:
            if field in p:p[field]=shifted_iso(p[field],years)
        s['timestamp']=[shifted_ts(t,years) for t in series['timestamp']]
    except ValueError:return None,'invalid_calendar_date'
    stop=datetime.combine(cutoff+timedelta(days=1),datetime.min.time(),timezone.utc).timestamp()
    if any(t>=stop for t in s['timestamp']):return None,'future_raw_timestamp'
    before=series['timestamp'];after=s['timestamp']
    assert all(a<b for a,b in zip(after,after[1:])),'Shift changed chronology'
    assert all(abs((b-a)-(y-x))<1e-5 for a,b,x,y in zip(before,before[1:],after,after[1:])),'Shift changed sampling intervals'
    assert abs(datetime.fromisoformat(p['start_utc']).timestamp()-after[0])<1e-5
    assert abs(datetime.fromisoformat(p['end_utc']).timestamp()-after[-1])<1e-5
    p['demo_date_shift']={'mode':POLICY,'offset_years':years,'cutoff':cutoff.isoformat()}
    p['date_shift_original']=original
    return {'payload':p,'series':s},None

def plan(connection,cutoff):
    rows=connection.execute('SELECT profile_key,source_workout_id,public_id,start_utc,payload_json,sensor_json FROM cycling_workouts ORDER BY profile_key,start_utc').fetchall()
    latest={}
    for row in rows:
        p=json.loads(row[4]);key=row[0]
        if p.get('demo_date_shift'):raise ValueError('Shifted records already exist; refusing to shift again')
        latest[key]=max(latest.get(key,p['date']),p['date'])
    offsets={key:cutoff.year-date.fromisoformat(day).year for key,day in latest.items()}
    kept=[];dropped=[];summary={}
    for row in rows:
        key=row[0];value,reason=transform(json.loads(row[4]),json.loads(row[5]),offsets[key],cutoff)
        info=summary.setdefault(key,{'before':0,'kept':0,'dropped':0,'offset_years':offsets[key],'original_latest':latest[key],'reasons':{}});info['before']+=1
        if reason:
            dropped.append((row,reason));info['dropped']+=1;info['reasons'][reason]=info['reasons'].get(reason,0)+1
        else:
            kept.append((row,value));info['kept']+=1
    if any(v['kept']==0 for v in summary.values()):raise ValueError('Policy would empty a profile; inspect preview before proceeding')
    for key,info in summary.items():
        dates=[value['payload']['date'] for row,value in kept if row[0]==key];info.update(first=min(dates),latest=max(dates))
    return kept,dropped,summary

def run(db_path,cutoff,apply=False):
    c=sqlite3.connect(db_path)
    try:
        exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cycling_date_shift_runs'").fetchone()
        if exists:
            row=c.execute('SELECT cutoff,report_json FROM cycling_date_shift_runs ORDER BY rowid DESC LIMIT 1').fetchone()
            if row:
                if row[0]!=cutoff.isoformat():raise ValueError('Already applied with a different cutoff; restore backup for a different policy')
                return {'status':'already_applied','report':json.loads(row[1])}
        kept,dropped,summary=plan(c,cutoff)
        result={'mode':POLICY,'cutoff':cutoff.isoformat(),'profiles':summary,'kept':len(kept),'quarantined':len(dropped),'status':'preview'}
        if not apply:return result
        backup=ROOT/'backups'/('before-bike-date-shift-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'));backup.mkdir(parents=True)
        with sqlite3.connect(backup/'pacewise.db') as dst:c.backup(dst)
        for f in ['data/cycling_seed.json','data/cycling_candidates.private.json','scripts/shift_bike_dates_final.py']:
            if (ROOT/f).exists():shutil.copy2(ROOT/f,backup/Path(f).name)
        manual=c.execute('SELECT * FROM workouts ORDER BY id').fetchall()
        converted={(row[0],str(row[1])):value for row,value in kept}
        removed={(row[0],str(row[1])) for row,reason in dropped}
        bundles={}
        for filename in ['cycling_seed.json','cycling_candidates.private.json']:
            path=ROOT/'data'/filename
            if not path.exists():continue
            bundle=json.loads(path.read_text());found=set()
            for profile in bundle['profiles']:
                shifted=[]
                for w in profile['workouts']:
                    key=(profile['profile_key'],str(w['source_workout_id']))
                    if key not in converted and key not in removed:raise ValueError('Seed/cache does not match active DB; stopped before mutation')
                    found.add(key)
                    if key in converted:shifted.append({**w,**converted[key]})
                profile['workouts']=shifted
                profile['audit']['date_shift']=summary[profile['profile_key']]
            if found!=set(converted)|removed:raise ValueError('Seed/cache lacks database rides; stopped before mutation')
            bundle['demo_date_shift']={'mode':POLICY,'cutoff':cutoff.isoformat()};bundles[path]=bundle
        c.execute('BEGIN IMMEDIATE')
        try:
            if c.execute('SELECT * FROM workouts ORDER BY id').fetchall()!=manual:raise ValueError('Concurrent manual write; retry')
            c.execute('CREATE TABLE cycling_shift_quarantine(profile_key TEXT,source_workout_id TEXT,public_id TEXT,start_utc TEXT,payload_json TEXT,sensor_json TEXT,reason TEXT,PRIMARY KEY(profile_key,source_workout_id))')
            c.execute('CREATE TABLE cycling_date_shift_runs(cutoff TEXT PRIMARY KEY,report_json TEXT NOT NULL)')
            for row,reason in dropped:
                c.execute('INSERT INTO cycling_shift_quarantine VALUES(?,?,?,?,?,?,?)',(*row,reason))
                c.execute('DELETE FROM cycling_workouts WHERE profile_key=? AND source_workout_id=?',(row[0],row[1]))
            for row,value in kept:
                c.execute('UPDATE cycling_workouts SET start_utc=?,payload_json=?,sensor_json=? WHERE profile_key=? AND source_workout_id=?',(value['payload']['start_utc'],json.dumps(value['payload']),json.dumps(value['series']),row[0],row[1]))
            for key,info in summary.items():
                audit=json.loads(c.execute('SELECT selection_json FROM cycling_profiles WHERE profile_key=?',(key,)).fetchone()[0]);audit['date_shift']=info
                c.execute('UPDATE cycling_profiles SET selection_json=? WHERE profile_key=?',(json.dumps(audit),key))
            assert c.execute('SELECT * FROM workouts ORDER BY id').fetchall()==manual
            result.update(status='applied',backup=str(backup.relative_to(ROOT)),source_script_sha256=hashlib.sha256((ROOT/'scripts/shift_bike_dates_final.py').read_bytes()).hexdigest(),manual_rows_preserved=len(manual))
            for path,bundle in bundles.items():
                temp=path.with_suffix('.json.shift-tmp');temp.write_text(json.dumps(bundle,ensure_ascii=False,separators=(',',':')));temp.replace(path)
            c.execute('INSERT INTO cycling_date_shift_runs VALUES(?,?)',(cutoff.isoformat(),json.dumps(result)))
            c.commit()
        except BaseException:
            c.rollback()
            for path in bundles:shutil.copy2(backup/path.name,path)
            raise
        (backup/'manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        return result
    finally:c.close()

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--db',type=Path,default=ROOT/'data/pacewise.db');ap.add_argument('--cutoff',type=date.fromisoformat,default=date(2026,10,22));ap.add_argument('--apply',action='store_true');a=ap.parse_args()
    print(json.dumps(run(a.db,a.cutoff,a.apply),ensure_ascii=False,indent=2))
