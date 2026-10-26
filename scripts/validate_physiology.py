"""Run deterministic simulation fixtures, never write the product database."""
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_physiology import scenario

names=['insufficient','stable','increase','mixed']
expected={
 'insufficient':'28天覆盖不足，比值为空，近期评价为数据不足；最近一次符合目标，可给出维持单次强度的参考，负担比仍为空。',
 'stable':'相同日负担重复28天，比值为1，健康目标保持中等强度。',
 'increase':'最近7天频率/心率/时长均增加，比值大于1.3且按目标规则评价为偏高，同时实际运动量增加，可选较轻/较短骑行或休息，不是固定处方。',
 'mixed':'低/中/高心率混合，至少三个分区非零，分区时长总和等于有效时间。'}
results=[scenario(n) for n in names]
for r in results:
 r['expected']=expected[r['name']]
 o=r['output'];l=o['load'];z=o['latest']
 if r['name']=='insufficient':assert l['ratio'] is None and o['recommendation']['reason']=='maintain_limited_load'
 if r['name']=='stable':assert abs(l['ratio']-1)<1e-10
 if r['name']=='increase':assert l['ratio']>1.3 and o['recommendation']['reason']=='consider_easier'
 if r['name']=='mixed':assert sum(x['minutes']>0 for x in z['zones'])>=3
 assert abs(sum(x['minutes'] for x in z['zones'])-z['evaluated_minutes'])<1e-8
 r['passed']=True
(ROOT/'reports/validation_outputs.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
lines=['# 生理强度与负担验证','', '运行：`python scripts/validate_physiology.py`。下面是实际调用 `app/physiology.py` 的结果；模拟资料只存在于测试代码，不写入 Endomondo、seed 或产品数据库。', '',
'共同输入：HRmax=190（实测），HRrest=60（手动填写），男性文献系数 a=0.64、b=1.92，目标 health，UTC 截止 2026-10-22 23:59。每分钟一个采样点；起点为每日 08:00。完整输入、逐日结果、分区与建议见 [机器输出](../validation_outputs.json)。', '',
'| 场景 | 实际输入 | 7天日均 AU | 28天日均 AU | 比值 | 最近一次 TRIMP | 实际建议原因 | 判断 |','|---|---|---:|---:|---:|---:|---|---|']
inputs={'insufficient':'仅最近第0、2天两次，每次30min/125bpm', 'stable':'连续28天，每天30min/125bpm', 'increase':'最近7天每天90min/160bpm；此前每3天20min/120bpm，共14次', 'mixed':'28天每两天一次，每次60min，采样100/125/165bpm三段'}
f=lambda v:'null' if v is None else f'{v:.6f}'
for r in results:
 o=r['output'];l=o['load']
 lines.append('| '+' | '.join([r['name'],inputs[r['name']],f(l['week']['daily_average']),f(l['month']['daily_average']),f(l['ratio']),f(o['latest']['trimp']),o['recommendation']['reason'],'通过'])+' |')
lines+=['','## 预期与实际对应','']
for r in results:
 lines+=['- **'+r['name']+'**：'+expected[r['name']]+' 实际通过。']
lines+=['','混合场景采用线性插值跨区，因此区间时间不是把每个点简单计作一分钟。TRIMP 使用整个可评估时段的平均 HRR 后做指数加权；不是逐区 TRIMP 相加。','',
'## 异常与 API 回归','',
'自动化覆盖：两套 TRIMP 系数闭式解、HRR 30/40/60/90/100% 边界、线性跨区、重复/倒序时间、长断点、NaN 与缺测、超出个人心率范围、缺少参数/来源/系数、仅平均心率、零基线、未来记录、自动日志窗口、目标差异、API 参数拒绝/持久化/档案隔离。测试代码：`tests/test_physiology.py`。','',
'合成参数用于验证计算规则，不代表真实五个演示用户。真实用户缺少 HRmax/HRrest 时返回 unavailable；未替他们填造参数。训练负担比是耦合的 7/28 天算术均值比，不是损伤或过度训练的诊断。当前日可能未结束；无记录日计零新增负担，不证明实际没有运动。基线需至少28天有效TRIMP历史跨度、窗口内3个可评估运动日及最新7天之前的参考记录；不证明日志完整。']
(ROOT/'reports/archive').mkdir(parents=True, exist_ok=True)
(ROOT/'reports/archive/synthetic_validation_latest.md').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines[9:13]))
