"""Read-only source scan, staged/idempotent import of real anonymised riders."""
import argparse,csv,collections,datetime,gzip,hashlib,hmac,json,re,sqlite3,sys,secrets
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.cycling_quality import process_ride, QUALITY
SOURCE=Path('/Users/My Precious/Work/rideduck/datasets/endomondoHR/bike_export')
# Real CSV shortlist. Final qualifications and all descriptions are computed, not personas.
CANDIDATES=[('rider-a', 'Rider A', '12200275'), ('rider-b', 'Rider B', '8799177'), ('rider-c', 'Rider C', '12309239'), ('rider-d', 'Rider D', '4203888'), ('rider-e', 'Rider E', '4535678')]

def prepare(source, only=None):
    required=['all_bike_workouts.csv','bike_users_summary.csv','all_bike_full_records.jsonl.gz','export_report.json']
    for name in required:
        if not (source/name).is_file():raise ValueError('Missing real source: '+str(source/name))
    end={};records=collections.defaultdict(list);uids={u for key,_,u in CANDIDATES if only is None or key==only}
    with (source/'all_bike_workouts.csv').open(encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            if row['user_id'] not in uids:continue
            try:
                if not 10<=float(row['duration_min'])<=360 or float(row['hr_coverage'])<.95:continue
                day=datetime.date.fromisoformat(row['date']);uid=row['user_id'];end[uid]=max(end.get(uid,day),day)
            except (ValueError,TypeError):continue
    secret_path=ROOT/'data/cycling_import.key'
    if not secret_path.exists():secret_path.write_text(secrets.token_hex(32));secret_path.chmod(0o600)
    secret=bytes.fromhex(secret_path.read_text().strip());audit=collections.defaultdict(collections.Counter)
    mapping={u:(key,label) for key,label,u in CANDIDATES};seen=set()
    with gzip.open(source/'all_bike_full_records.jsonl.gz','rt') as f:
        for index,line in enumerate(f,1):
            match=re.search(r'"userId"\s*:\s*(\d+|"\d+")',line)
            if not match or match.group(1).strip('"') not in uids:continue
            raw=json.loads(line);uid=str(raw['userId']);ts=raw.get('timestamp') or []
            try:day=datetime.datetime.fromtimestamp(ts[0],datetime.timezone.utc).date()
            except (ValueError,TypeError,IndexError,OverflowError):continue
            if not 0<=(end[uid]-day).days<180:continue
            wid=str(raw['id']);audit[uid]['source_window_records']+=1
            if (uid,wid) in seen:audit[uid]['duplicate']+=1;continue
            seen.add((uid,wid));public='c_'+hmac.new(secret,(uid+':'+wid).encode(),hashlib.sha256).hexdigest()[:24]
            result,reason=process_ride(raw,public)
            if reason:audit[uid][reason]+=1;continue
            records[uid].append({'source_workout_id':wid,**result});audit[uid]['accepted']+=1
    profiles=[]
    for key,label,uid in CANDIDATES:
        if uid not in uids:continue
        rows=sorted(records[uid],key=lambda x:x['payload']['start_utc'])
        if len(rows)<5:raise ValueError('Insufficient qualified real rides for '+label+': '+str(len(rows)))
        profiles.append({'profile_key':key,'label':label,'source_user_id':uid,'audit':dict(audit[uid]),'workouts':rows})
    return {'source_dir':str(source),'processor_sha256':hashlib.sha256((ROOT/'app/cycling_quality.py').read_bytes()).hexdigest(),'quality_config':QUALITY,'profiles':profiles}

def source_signature(source):
    names=['all_bike_workouts.csv','bike_users_summary.csv','all_bike_full_records.jsonl.gz','export_report.json']
    return {name:{'bytes':(source/name).stat().st_size,'mtime_ns':(source/name).stat().st_mtime_ns} for name in names}

def apply(bundle,limit):
    seed={**bundle,'profiles':bundle['profiles'][:limit]}
    with sqlite3.connect(ROOT/'data/pacewise.db') as guard:
        shifted=guard.execute("SELECT 1 FROM sqlite_master WHERE name='cycling_date_shift_runs'").fetchone()
        if shifted and not bundle.get('demo_date_shift'):raise ValueError('Database dates were shifted; restore the matching original backup before importing unshifted source records.')
    from app.cycling_store import initialize
    db_path=ROOT/'data/pacewise.db'
    if db_path.exists():
        backup=ROOT/'backups'/('cycling-import-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.db')
        backup.parent.mkdir(exist_ok=True)
        with sqlite3.connect(db_path) as src,sqlite3.connect(backup) as dst:src.backup(dst)
    with sqlite3.connect(db_path) as c:initialize(c,seed)
    temp=ROOT/'data/cycling_seed.json.tmp';temp.write_text(json.dumps(seed,ensure_ascii=False,separators=(',',':')));temp.replace(ROOT/'data/cycling_seed.json')
    return [{'profile':p['profile_key'],'accepted':len(p['workouts']),'audit':p['audit']} for p in seed['profiles']]

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--source',type=Path,default=SOURCE);ap.add_argument('--profiles',type=int,choices=range(1,6),default=1);ap.add_argument('--refresh-profile',choices=[p[0] for p in CANDIDATES]);ap.add_argument('--rebuild-cache',action='store_true');ap.add_argument('--prepare-only',action='store_true');args=ap.parse_args()
    cache=ROOT/'data/cycling_candidates.private.json'
    if args.rebuild_cache or args.refresh_profile:
        with sqlite3.connect(ROOT/'data/pacewise.db') as guard:
            if guard.execute("SELECT 1 FROM sqlite_master WHERE name='cycling_date_shift_runs'").fetchone():raise ValueError('Restore the matching pre-shift backup before rebuilding unshifted candidates.')
    signature=source_signature(args.source)
    if not cache.exists() or args.rebuild_cache:
        fresh=prepare(args.source);fresh['source_signature']=signature
        cache.write_text(json.dumps(fresh,ensure_ascii=False,separators=(',',':')))
    bundle=json.loads(cache.read_text())
    expected_owners=[(key,uid) for key,_,uid in CANDIDATES]
    if [(p['profile_key'],p['source_user_id']) for p in bundle['profiles']]!=expected_owners:raise ValueError('Cached rider selection changed; rebuild cache.')
    if bundle.get('processor_sha256')!=hashlib.sha256((ROOT/'app/cycling_quality.py').read_bytes()).hexdigest():raise ValueError('Quality processor changed; rebuild cache.')
    if Path(bundle['source_dir']).resolve()!=args.source.resolve() or bundle.get('source_signature')!=signature or bundle['quality_config']!=QUALITY:
        raise ValueError('Source or quality rules changed; use --rebuild-cache to scan real source again.')
    if args.refresh_profile and bundle.get('demo_date_shift'):raise ValueError('Cannot refresh a single unshifted profile into a shifted snapshot; restore matching backup first.')
    if args.refresh_profile:
        fresh=prepare(args.source,args.refresh_profile)['profiles'][0]
        bundle['profiles']=[fresh if p['profile_key']==args.refresh_profile else p for p in bundle['profiles']]
        cache.write_text(json.dumps(bundle,ensure_ascii=False,separators=(',',':')))
    print(json.dumps([{'profile':p['profile_key'],'count':len(p['workouts']),'audit':p['audit']} for p in bundle['profiles']],indent=2))
    if not args.prepare_only:print('IMPORTED',json.dumps(apply(bundle,args.profiles)))
