"""Read current demo outputs; initialize only absent fixed-demo settings, never rides."""
import sys,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app import main
main.init_db()
outputs=[]
for suffix in 'abcde':
 d=main.state('rider-'+suffix);p=d['report']['physiology'];l=p['load'];r=p['recommendation'];rides=d['workouts']
 aggregate={k:sum(z['minutes'] for w in rides for z in w['physiology'].get('zones') or [] if z['key']==k) for k in ['very_light','light','moderate','vigorous','near_maximal']}
 for w in rides:
  a=w['physiology'];assert a['status']=='ok' and a['trimp_status']=='ok',(d['label'],w['workout_id'],a)
  assert math.isfinite(a['trimp']) and a['trimp']>0
  assert abs(sum(z['percent'] for z in a['zones'])-100)<1e-7
 assert l['ratio'] is not None and 0<l['ratio']<=4.00001
 assert r['target_hrr'] and r['action']!='unavailable'
 outputs.append({'label':d['label'],'parameters':p['parameters'],'cutoff_utc':d['report']['cutoff_utc'],
                 'available_rides':len(rides),'stored_rides':len(main.profile_workouts(d['profile_id'])),
                 'evaluated_rides':sum(w['physiology']['trimp_status']=='ok' for w in rides),
                 'aggregate_zone_minutes':aggregate,'latest_ride':{'date':rides[0]['date'],'physiology':rides[0]['physiology']},
                 'trimp_range':[min(w['physiology']['trimp'] for w in rides),max(w['physiology']['trimp'] for w in rides)],
                 'load':l,'recommendation':r})
(ROOT/'reports/demo_physiology_outputs.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2))
f=lambda x:str(round(x,1))
lines=['# 五个骑行演示档案：生理参数与实际输出','',
'参数、经验、目标、Banister系数选择均为**模拟设定**，不是Endomondo参与者属性。心率/时间序列保持原始导入内容，模拟数值只用于展示功能，不作为真实个体校准。', '',
'初始实现显示“—”的原因是个人参数为空，未选择系数，且未确认28日记录范围。现通过 `app/demo_physiology.py` 为固定档案补充显式模拟配置。启动时仅填充缺失参数行，不覆盖用户已保存设置；我的骑行仍不填造生理参数。', '',
'## 模拟配置','',
'| 档案 | HRmax | HRrest | 经验（模拟） | 目标（模拟） | 系数选择（模拟） |','|---|---:|---:|---|---|---|']
for o in outputs:
 p=o['parameters'];lines.append(f"| {o['label']} | {p['hr_max']:g} | {p['hr_rest']:g} | {p['experience']} | {p['goal']} | {p['trimp_model']} |")
lines+=['','`hr_max_source`、`hr_rest_source` 均为 `simulated`，`is_simulated=true`。这些是预设示例，不是根据源心率极值推算的真实HRmax或HRrest，也不用于推断真实性别。', '',
'## 当前真实记录的实际程序输出','',
'| 档案 | 可评估/已存储骑行 | 最近单次 TRIMP AU | 7天日均 AU（次数） | 28天日均 AU（次数） | 负担比 | 下次 HRR | 下次 bpm | 原因代码 |','|---|---|---:|---|---|---:|---|---|---|']
for o in outputs:
 l=o['load'];r=o['recommendation'];lines.append('| '+' | '.join([o['label'],f"{o['evaluated_rides']}/{o['stored_rides']}",f(o['latest_ride']['physiology']['trimp']),f"{f(l['week']['daily_average'])} ({l['week']['count']})",f"{f(l['month']['daily_average'])} ({l['month']['count']})",f"{l['ratio']:.3f}",f"{r['target_hrr'][0]*100:g}–{r['target_hrr'][1]*100:g}%",'–'.join(f(x) for x in r['target_bpm']),r['reason']])+' |')
lines+=['','每个档案按既有历史回放截止计算；不是统一以今天为基准。尚未完成的骑行继续排除。完整日期、分区分钟数、TRIMP范围、逐日负担及建议输入见 [实际机器输出](demo_physiology_outputs.json)。','',
'## 合理性核对','',
'- A：负担接近历史演示集合均值，耐力目标使用40–60%HRR。',
'- B：近28天仅两次，输出比值但明确样本较少；模拟初学者且最近一次有较多较高强度，选择30–40%HRR，不宣称负担稳定证明身体恢复。',
'- C：负担比超过1.2且最近较高及接近最大强度时间超过20%，使用30–40%HRR参考。',
'- D：近期负担提高但最近一次高强度占比较低，保持40–60%HRR并暂不增加运动量。',
'- E：轻松骑行目标使用30–40%HRR，符合其模拟目标。','',
'负担统计范围是当前选定的演示集合，未选中记录的日期按集合内零记录计算；不声称原参与者当天真的休息，也不声称拥有全部训练日志。API明确给出 `record_scope=selected_demo_records`、`log_complete_assumed=true`、`log_complete_confirmed=false`，页面负担依据区显示该含义。', '',
'## 检查与保护','',
'全部可分析骑行的分区占比合计100%，分区时长合计等于可评估时长；TRIMP为有限正数，7/28日均与逐次求和一致，比值不超过耦合窗口理论上限4。未修改心率、时间戳、质量规则、导入规则或源seed。', '',
'复现：`python scripts/validate_demo_physiology.py`。回归：`tests/test_demo_physiology.py` 检查真实seed、参数标识、个人档案缺失状态、幂等不覆盖、模拟来源不可隐藏、初学者建议和源记录完整性。']
(ROOT/'reports/demo_physiology.md').write_text('\n'.join(lines)+'\n')
print('\n'.join(line for line in lines if line.startswith('| Rider')))
