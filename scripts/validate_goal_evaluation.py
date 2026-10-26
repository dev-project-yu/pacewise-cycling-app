"""Read current profiles and record P0 rule evidence; never edit product records."""
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.main import state
from app.physiology import recommendation
results=[]
for suffix in 'abcde':
 d=state('rider-'+suffix);p=d['report']['physiology']
 for w in [p['intensity_evaluation']['latest'],p['intensity_evaluation']['recent_five']]:
  if w['zones']:assert abs(sum(z['percent'] for z in w['zones'])-100)<1e-7
 results.append({'profile_key':'rider-'+suffix,'label':d['label'],'cutoff_utc':d['report']['cutoff_utc'],'parameters':p['parameters'],
 'evaluation':p['intensity_evaluation'],'load':p['load'],'recommendation':p['recommendation']})
# Same final A records; vary only ratio. These are counterfactual rule checks.
d=state('rider-a');p=d['report']['physiology'];boundaries=[]
for ratio in [None,.799,.8,1.,1.000001,1.22,1.3,1.300001]:
 r=recommendation(d['workouts'],dict(p['load'],ratio=ratio),p['parameters'],p['intensity_evaluation'])
 boundaries.append(dict(ratio=ratio,state=r['load_state'],reason=r['reason'],target_hrr=r['target_hrr'],target_kind=r['target_kind']))
 if ratio is None or ratio<=1.3:assert r['reason']=='above_goal' and r['target_hrr']==[.4,.6]
 else:assert r['reason']=='consider_easier' and r['target_kind']=='optional_light'
(ROOT/'reports/goal_evaluation_outputs.json').write_text(json.dumps({'profile_alias_mapping_before_final_order':{'rider-c':'rider-a','rider-d':'rider-b','rider-a':'rider-c','rider-b':'rider-d','rider-e':'rider-e'},'profiles':results,'a_counterfactuals':boundaries},ensure_ascii=False,indent=2))
f=lambda v:'—' if v is None else f'{v:.2f}'
lines=['# P0 目标评价与建议：实际账号验证','','日期：2026-10-26。运行 `python scripts/validate_goal_evaluation.py`；只读取现有账号，不替换用户记录。完整分区、参数、截止、限制与触发字段：[JSON](goal_evaluation_outputs.json)。最终档案标识映射和不变性检查见[顺序验证](archive/demo_order_validation.md)。', '',
'| 账号 | 目标 HRR | 最新目标内/以上 % | 近五次目标内/以上 % | 比值/状态 | 实际建议分支 | 心率参考 |',
'|---|---|---|---|---|---|---|']
for r in results:
 e=r['evaluation'];a=e['latest'];b=e['recent_five'];rec=r['recommendation'];l=r['load'];target=rec['target_bpm']
 ref='无精确建议' if target is None else ('< '+f(target[1]) if rec['target_kind']=='goal_upper_bound' else f(target[0])+'–'+f(target[1]))+' bpm / '+rec['target_kind']
 lines.append('| '+' | '.join([r['label'],r['parameters']['goal']+' '+str([a['thresholds']['lower_hrr'],a['thresholds']['upper_hrr']]),f(a['focus_percent'])+'/'+f(a['above_percent']),f(b['focus_percent'])+'/'+f(b['above_percent']),f(l['ratio'])+' / '+l['load_state'],rec['reason'],ref])+' |')
lines+=['','## 时长、次数和运动天数','','数值格式为“有效分钟 / 次数 / 不同运动日期数”。同日多次不重复计为多个运动日。负担窗口为截止日及前6个UTC日，含未结束当日；变化判断另比较截止日前两个完整7日窗，不把部分日直接对比完整日。','',
'| 账号/UTC截止 | 负担窗口最近7日 | 最近完整7日 | 此前完整7日 | 可比较/增加维度 |', '|---|---|---|---|---|']
for r in results:
 c=r['recommendation']['activity_context'];fmt=lambda w:f(w['minutes'])+' / '+str(w['count'])+' / '+str(w['active_days'])
 lines.append('| '+' | '.join([r['label']+' '+r['cutoff_utc'],fmt(c['recent_window']),fmt(c['complete_week']),fmt(c['previous_complete_week']),str(c['comparison_available'])+' / '+str(c['increased_dimensions'])])+' |')
lines+=['','## 逐账号触发解释','',
'- A：最新与近期均偏高，1.311908属负担明显增加；完整周时长、次数及运动天数也增加，才提供轻强度/短骑/休息选项。30–40%只是可选轻强度类别，不是比值推出的最佳处方。',
'- B：最新与近期均匹配，1.680060且运动量增加；原目标仅作强度参考，明确不增加时长/频率，并可短骑或休息。',
'- C：超过easy分配，负担维持；参考原目标上限，显示<40%HRR对应上限，不把0%HRR/静息心率列作骑行下限。',
'- D：最新及近五次分配偏高，28天基线不足、负担未知；建议优先参考原40–60%目标，不写负担稳定。完整周对比虽可计算，日志完整性仍未知。',
'- E：最新手动记录无可用心率时序，不用较早记录生成精确下一次目标。原记录保留。',
'','## A 同输入、仅改变比值的反事实测试','','| 比值 | 状态 | 建议分支 | HRR参考类型 |','|---|---|---|---|']
for b in boundaries:lines.append('| '+str(b['ratio'])+' | '+b['state']+' | '+b['reason']+' | '+b['target_kind']+' |')
lines+=['','1.22、1.30均回原目标；>1.3也需要最新与近期偏高、日期相关和实际运动量增加。该组合仍是保守产品假设，不是经验证处方。',
'','## 保留的项目分配阈值与限制','',
'health：目标40–60%HRR，目标内≥50%、以上≤30%、近最大≤5%；endurance：40–60%，≥60%/≤20%/≤5%；easy：<40%，≥80%/≤20%/≤2%。保留原数值及严格大于上限的比较。它们只是项目目标分配规则，既非生理安全线，也非最佳训练分配证据。',
'先保留实际分区分钟/比例，再作目标匹配；目标内不足命名为target_time_shortfall，不等于实际强度偏低。只有所有有效时间低于目标下限才明确描述这一观察事实；无骑行意图输入，因此仍需“若不是刻意轻松骑”的条件。',
'近五次仍按有效分钟加权，至少3条且所有选中时序可用才给匹配评价；超过负担窗口只作为较早分布，不独立触发当前轻松骑建议。最新改善优先保留，同时分别说明近期仍偏离。',
'基线充分性是项目数据门槛：有效TRIMP历史跨度≥28日、近28日≥3个不同有效运动日、最近7日前有有效记录；不证明完整训练日志或恢复充分。',
'HRR、会话均值Banister TRIMP、7/28日均公式未改。ACSM支持相对强度类别，Polar支持描述性负担方法；不支持60/20/5或本项目建议分支的个人效果。原审查及来源：[审查](archive/recommendation_rule_audit.md)；实施范围及检查：[P0验证与修改记录](archive/recommendation_p0_validation.md)。']
(ROOT/'reports/goal_evaluation.md').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines[6:11]))
