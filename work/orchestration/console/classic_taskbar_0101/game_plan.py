"""Intersect console choices with existing supervised steps. A plan grants no input rights."""
from pathlib import Path
from datetime import date
import os,json
from daily_rules import validate

def load_plan(path=None):
    path=path or Path(os.environ['LOCALAPPDATA'])/'FurinaPet'/'ClassicR3'/'daily_profiles.json'
    if path.stat().st_size>32768:raise ValueError('计划格式无效')
    return validate(json.loads(path.read_text('utf-8-sig')))

def scopes(profiles,day):
    rows=validate(profiles)
    selected={r['slot']:enabled(r,day) for r in rows}
    if not all(r['included'] for r in rows if r['slot'] in ('gi_a','gi_b')):
        for k in ('gi_a','gi_b'):selected[k].difference_update({'G21','G28'})
    return selected

def enabled(row,day):
    if not row['included']:return set()
    slot=row['slot']
    goal=row['goal']
    if slot.startswith('gi_'):
        codes='G01 G21 G22 G27 G28'
        if goal!='none':codes+=' G02 G03 G03B G07'
        if goal in ('gi_auto','gi_onslaught'):codes+=' G08 G09 G10 G11 G12 G23 G25 G31'
        if row['routine']:codes+=' G04 G05 G06 G32 G33'
        if row['pass_mail']:codes+=' G13 G14'
        if row['events']:codes+=' G15 G24 G26'
        if row['home'] and date.fromisoformat(day).weekday() in (0,2,5):codes+=' G16'
        if row['encounters'] and slot=='gi_a':codes+=' G17 G18 G19 G20 G29 G30 G34 G35'
    elif slot=='sr':
        codes='S10'
        if goal=='sr_training':codes+=' S01 S02 S03 S04 S12'
        if row['routine']:codes+=' S05'
        if row['pass_mail']:codes+=' S06 S07 S08'
        if row['events']:codes+=' S09 S11'
    else:
        codes='Z01 Z02 Z12 Z27'
        if goal=='zzz_disc':codes+=' Z04 Z05 Z06 Z13 Z24 Z25'
        if row['routine']:codes+=' Z03 Z07 Z14 Z15 Z16 Z17 Z18 Z19 Z20 Z21 Z22 Z23'
        if row['pass_mail']:codes+=' Z08 Z09 Z10'
        if row['events']:codes+=' Z11 Z26'
    return set(codes.split())
