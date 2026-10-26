"""Fictional calibration/persona fixtures, NOT Endomondo participant attributes.
Published together with code so a clean seed initialization is demonstrable.
Values are explicit examples, never estimated from a rider's HR extrema.
"""
import json
from datetime import datetime, timezone

PRESETS = {
    'rider-a': {'hr_max':220.,'hr_rest':48.,'experience':'experienced','goal':'endurance','trimp_model':'male'},
    'rider-b': {'hr_max':190.,'hr_rest':62.,'experience':'regular','goal':'health','trimp_model':'female'},
    'rider-c': {'hr_max':210.,'hr_rest':60.,'experience':'beginner','goal':'easy','trimp_model':'male'},
    'rider-d': {'hr_max':185.,'hr_rest':65.,'experience':'beginner','goal':'health','trimp_model':'female'},
    'rider-e': {'hr_max':195.,'hr_rest':55.,'experience':'regular','goal':'endurance','trimp_model':'male'},
}

def initialize_demo_parameters(c):
    """Fill only absent settings for existing fixed demos; never overwrite edits."""
    for key, preset in PRESETS.items():
        start=c.execute('SELECT min(start_utc) FROM cycling_workouts WHERE profile_key=?',(key,)).fetchone()[0]
        if not start: continue
        params={**preset,'is_simulated':True,'hr_max_source':'simulated','hr_rest_source':'simulated',
                'log_complete':True,'history_start':start[:10],
                'simulation_note':'Fictional physiology, experience, goal and coefficient choice; actual Endomondo HR samples. Load covers selected demo records only.'}
        c.execute('INSERT OR IGNORE INTO physiology_profiles VALUES(?,?,?)',
                  (key,json.dumps(params),datetime.now(timezone.utc).isoformat()))
