"""Cycling observations only. Quality gates are engineering checks, not physiology."""
import math
import hashlib
from datetime import datetime, timezone
from statistics import median

QUALITY = {'max_gap_s':60, 'minimum_duration_s':600, 'maximum_duration_s':21600,
           'minimum_time_coverage':.90, 'minimum_hr_coverage':.90,
           'minimum_speed_coverage':.90, 'maximum_speed_kmh':100,
           'hr_bounds':[40,230], 'altitude_bounds':[-500,9000], 'moving_speed_kmh':3}


def numeric(value):
    if isinstance(value,bool):return None
    try:
        value=float(value)
        return value if math.isfinite(value) else None
    except (ValueError,TypeError):return None


def haversine(a,b,c,d):
    lat1,lat2=math.radians(a),math.radians(c)
    x=math.sin((lat2-lat1)/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin(math.radians(d-b)/2)**2
    return 6371*2*math.asin(min(1,math.sqrt(x)))


def process_ride(raw, public_id, now=None):
    now=now or datetime.now(timezone.utc)
    ts=[numeric(v) for v in raw.get('timestamp',[])]
    n=len(ts)
    if n<2 or any(t is None for t in ts):return None,'invalid_timestamp'
    if any(b<=a for a,b in zip(ts,ts[1:])):return None,'non_increasing_timestamp'
    if ts[0]<946684800 or ts[-1]>now.timestamp():return None,'timestamp_outside_observed_past'
    elapsed=ts[-1]-ts[0]
    if not QUALITY['minimum_duration_s']<=elapsed<=QUALITY['maximum_duration_s']:return None,'abnormal_span'
    def series(key):
        values=raw.get(key,[])
        return [numeric(v) for v in values] if isinstance(values,list) and len(values)==n else [None]*n
    hr,sp,lat,lon,alt=[series(k) for k in ['heart_rate','speed','latitude','longitude','altitude']]
    if len({v for v in sp if v is not None})<3:sp=[None]*n
    hr=[v if v is not None and QUALITY['hr_bounds'][0]<=v<=QUALITY['hr_bounds'][1] else None for v in hr]
    alt=[v if v is not None and QUALITY['altitude_bounds'][0]<=v<=QUALITY['altitude_bounds'][1] else None for v in alt]
    if len({v for v in alt if v is not None})<3:alt=[None]*n
    def gps(i):return lat[i] is not None and lon[i] is not None and -90<=lat[i]<=90 and -180<=lon[i]<=180 and (lat[i],lon[i])!=(0,0)
    valid_time=hr_time=native_time=gps_time=distance_time=moving=0.
    distance=hr_integral=alt_time=gain=0.;gps_jumps=0
    samples={'timestamp':[],'heart_rate':[],'speed':[],'altitude':[]}
    gps_cells=[];distance_sources=set();speed_intervals=[];hr_values=[];hr_weights=[]
    altitude_origin=next((a for a in alt if a is not None),None)
    for i in range(n):
        samples['timestamp'].append(ts[i]);samples['heart_rate'].append(hr[i]);samples['speed'].append(None)
        samples['altitude'].append(alt[i]-altitude_origin if alt[i] is not None and altitude_origin is not None else None)
        if gps(i):
            cell=(round(lat[i],2),round(lon[i],2))
            if not gps_cells or gps_cells[-1]!=cell:gps_cells.append(cell)
        if not i:continue
        dt=ts[i]-ts[i-1]
        if dt>QUALITY['max_gap_s']:continue
        valid_time+=dt
        if hr[i] is not None and hr[i-1] is not None:
            value=(hr[i]+hr[i-1])/2;hr_time+=dt;hr_integral+=value*dt;hr_values.append(value);hr_weights.append(dt)
        gs=None
        if gps(i) and gps(i-1):
            candidate=haversine(lat[i-1],lon[i-1],lat[i],lon[i])*3600/dt
            if candidate<=QUALITY['maximum_speed_kmh']:gs=candidate;gps_time+=dt
            else:gps_jumps+=1
        speed=None;source=None
        if all(v is not None and 0<=v<=QUALITY['maximum_speed_kmh'] for v in [sp[i-1],sp[i]]):
            speed=(sp[i-1]+sp[i])/2;source='recorded_speed';native_time+=dt
        elif gs is not None:speed=gs;source='gps_derived'
        if speed is not None:
            distance+=speed*dt/3600;distance_time+=dt;distance_sources.add(source);speed_intervals.append((speed,dt));samples['speed'][i]=speed
            if speed>=QUALITY['moving_speed_kmh']:moving+=dt
        if alt[i] is not None and alt[i-1] is not None and gs is not None:
            alt_time+=dt;delta=alt[i]-alt[i-1]
            # Reject vertical spikes; this remains a noisy descriptive estimate.
            if 1<=delta<=min(30,dt*2):gain+=delta
    if valid_time/elapsed<QUALITY['minimum_time_coverage']:return None,'time_gaps'
    if hr_time/elapsed<QUALITY['minimum_hr_coverage']:return None,'insufficient_heart_rate'
    finite_hr=[v for v in hr if v is not None]
    if len(set(finite_hr))<3:return None,'flat_heart_rate'
    usable_speed=distance_time/elapsed>=QUALITY['minimum_speed_coverage']
    source=('mixed_speed' if len(distance_sources)>1 else next(iter(distance_sources))) if usable_speed and distance_sources else 'unavailable'
    # Route context stays server-side. No coordinates, source URL or source IDs in responses.
    route_key=hashlib.sha256(repr(gps_cells).encode()).hexdigest() if len(gps_cells)>=3 and gps_time/elapsed>=.9 and gps_jumps==0 else None
    start=datetime.fromtimestamp(ts[0],timezone.utc).isoformat()
    mean=hr_integral/hr_time if hr_time else None
    payload={'workout_id':public_id,'date':start[:10],'start_utc':start,'activity':'cycling',
      'end_utc':datetime.fromtimestamp(ts[-1],timezone.utc).isoformat(),'source':'imported','workout_type':None,'intensity':'unknown','duration_min':valid_time/60,
      'elapsed_duration_min':elapsed/60,'effective_duration_min':valid_time/60,
      'moving_duration_min':moving/60 if usable_speed else None,
      'distance_km':distance if usable_speed and distance>0 else None,
      'avg_speed_kmh':distance*3600/distance_time if usable_speed else None,
      'hr_mean':mean,'hr_max_observed':max(finite_hr) if finite_hr else None,
      'hr_std':math.sqrt(sum(w*(v-mean)**2 for v,w in zip(hr_values,hr_weights))/hr_time) if hr_time else None,
      'altitude_gain_m':gain if alt_time/elapsed>=.9 and gps_jumps==0 else None,
      'speed_source':source,'speed_confidence':'measured' if source=='recorded_speed' else 'approximate' if usable_speed else 'unavailable',
      'route_key':route_key,'quality':{'time_coverage':valid_time/elapsed,'hr_coverage':hr_time/elapsed,
      'speed_coverage':distance_time/elapsed,'native_speed_coverage':native_time/elapsed,
      'gps_coverage':gps_time/elapsed,'altitude_coverage':alt_time/elapsed,'gps_jump_segments':gps_jumps},
      'note':''}
    if not usable_speed:samples['speed']=[None]*n
    return {'payload':payload,'series':samples},None
