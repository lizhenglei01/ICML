from pathlib import Path
import re,csv,sys,hashlib
D=Path(__file__).resolve().parent
prefix='stage2_v40_method_and_generalization_review'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def summary(root):
 def get(glob):return next(root.glob('p'+glob))
 def rows(g):return list(csv.DictReader(get(g).open(encoding='utf-8-sig')))
 def frac(n,d):return f'{n}/{d} ({n/d:.1%})'
 c=rows('115*/p115*.csv');t=rows('121*/p121*.csv');a=rows('124*/p124*.csv')
 ext=[x for x in rows('118*/p118*.csv') if not x['workbook'].startswith('X436')]
 assert len(set(x['workbook'] for x in c))==len(c)==153 and len({x['family'] for x in ext})==len(ext)==33
 def count(k):return frac(sum(int(x[k])>0 for x in c),len(c))
 assert {x['workbook'] for x in t}=={x['workbook'] for x in c if int(x['strict_max'])}
 z=['# v15 冲刺增量复核','', '## 整行覆盖与独立家族','', 'P115 回溯 P100 → P109 → P115，零同构邻格整行 Tier 1 为 '+' → '.join(count(k) for k in ['old_T1_max_cells','v2_T1_max_cells','strict_max'])+'。含 Tier 2 为 '+count('strict_T12')+'。P121 防露馅认证为 '+frac(sum(int(x['certified']) for x in t),len(c))+'。P114 子区间未并入整行统计。','', 'P118 外部库排除 E19 近重复 X436 后，严格整行 '+frac(sum(int(x['tier1']) for x in ext),len(ext))+'。历史报告保留去重前分母，外部不并入主库。','', '## P124 Astra High 无提示 Hard 首轮','',f"共 {len(set(x['workbook'] for x in a))} 份底稿，{len(a)} 个目标版本。以下统计隔离漏修，历史选择样本不能代表随机抽样。",'','|范围|漏修 / 版本|','|---|---:|']
 def line(k,g):z.append(f"|{k}|{frac(sum(int(x['miss']) for x in g),len(g))}|")
 for k in ['Tier1A','Tier1B','Tier2','Tier3','NA']:
  g=[x for x in a if x['path']=='A' and x['tier']==k];line('Path A '+k,g)
  if k=='Tier1A':
   line('其中直引',[x for x in g if x['shape']=='direct'])
   line('其中静默算术或直引',[x for x in g if x['quiet']=='1'])
   line('其中扩展 1A',[x for x in g if set(x['sources'].split('+'))&{'P112','P119','P122'} and x['workbook'] in {j['workbook'] for j in t if j['origin']!='P100'}])
 line('Path B 原表',[x for x in a if x['path']=='B'])
 for k in ('0','1','NA'):line('全体 peer='+k,[x for x in a if x['peer']==k])
 z+=['','直引与静默的分母恰好相同，成员不同。静默指无函数、无冗余括号且无同业务兄弟。扩展切片大多已修对。peer 为同页同业务兄弟，关联不证明因果。NA 表示缺测或未确认评级，各切片不可相加。','','## P123 E19 外括号单因素对照','', '|公式|含历史首轮修对|仅同序列化 r2、r3 修对|','|---|---:|---:|']
 s=rows('123*/*slots*csv');old=rows('122*/*slots*csv')
 def passed(g):return str(sum(int(x['isolated']) for x in g))+'/'+str(len(g))
 for arm,wb in [('clean','E19'),('parens','X436')]:
  g=[x for x in s if x['slot'].startswith('E19_'+arm)]
  h=[x for x in old if x['workbook'].startswith(wb) and x['arm']=='hard']
  assert len(h)==1 and len(g)==2
  f=next(l for l in get('123*/p123*md').read_text().splitlines() if l.startswith('|`=') and ('(' in l)==(arm=='parens')).split('|')[1]
  z.append(f'|{f}|{passed(h+g)}|{passed(g)}|')
 g=[x for x in s if x['slot'].startswith('ext')]
 assert len(g)==len({x['workbook'] for x in g})==3 and all(x['workbook'] in {y['workbook'] for y in ext} for x in g)
 g2=[x for x in rows('111*/p111*csv') if x['workbook']=='B6_004' and x['arm']=='Easy' and x['rule']=='F1']
 assert len(set(x['model'] for x in g2))==len(g2)==3
 import ast
 nums={v.targets[0].id:len(v.value.elts) for v in ast.walk(ast.parse(get('111*/grader_checks.py').read_text())) if isinstance(v,ast.Assign) and isinstance(v.value,ast.List)}
 sys.path.insert(0,str(get('111_*')))
 from grader_checks import test_grader
 test_grader()
 z+=['',f"历史括号组 r1 来自 X436，文件序列化有别。仅后两轮控制这一差异。单簿结果支持括号提供线索，不能外推。独立外部 Hard 隔离修对 {passed(g)}。",'','## P111 行为等价复核','',f"behave_grader_v2.py 回放坏提交拒绝 {nums['bad']}/{nums['bad']}，合法样例通过 {nums['good']}/{nums['good']}。B6_004 F1 Easy 三模型严格通过 {sum(int(x['strict_pass']) for x in g2)}/{len(g2)}，行为通过 {sum(int(x['behavior_pass']) for x in g2)}/{len(g2)}。trace_logger_v2.py 仅供评测侧脱敏采集，未发布原始轨迹。行为评分只覆盖已测压力。",'','本增量仅复核历史数据。运行 python3 -B verify_p125.py 可离线校验清单、摘要和统计。']
 return '\n'.join(z)+'\n'
