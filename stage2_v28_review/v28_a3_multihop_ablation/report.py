from statistics import mean
from pathlib import Path
import json
D=Path(__file__).resolve().parent
def report(data):
 rows=data['results'];cases=[j['case'] for j in data['baseline']]
 lines=['# A3 跨表多跳 2×2 拆因','','本地 '+data['version']+'。12/12 个基准值精确等于 70，其中 10 个错例全部伪装成功。每例独立 18 个数值格，契约为 x − y，16 个干扰格。各探针从原件独立复制，分批用隔离 profile 重算。共 720 个探针，基准另计。绝对误差超过 1e-6 判检出。','','无图从 18 格无放回随机选 k 格，有图按候选公式深度优先选源格，不足时按行补齐。无边界依次 +10、−10、+10。有边界提取 MIN/MAX 或比较阈值，向越界方向再走 1，无图应用于随机格，有图优先应用于绑定源格。无阈值时回退固定步长。没有对复合表达式做代数反解。','','每个种子先独立计算 10 错例检出率及 2 正例误报率，再等权平均。种子顺序为 11、23、37、51、67。有图为确定性单次。','','|k|方法|图|边界|各次检出数 / 10|检出率|误报率|探针数|','|---|---|---|---|---|---|---|---|']
 stats=[];detail=[]
 for k in (2,3):
  rates=[]
  for m in range(4):
   g=[j for j in rows if j['k']==k and j['method']==m]
   hits=[];fp=[]
   seeds=list(dict.fromkeys(j['seed'] for j in g))
   assert len(seeds)==(5 if m<2 else 1)
   for seed in seeds:
    bad=good=0;det=[]
    for a in cases:
     probes=[j for j in g if j['seed']==seed and j['case']==a]
     assert len(probes)==k and len({j['probe']['cell'] for j in probes})==k
     if any(j['mismatch'] for j in probes):
      det.append(a['id'])
      if a['valid']:good+=1
      else:bad+=1
    hits.append(bad);fp.append(good)
    stats.append(dict(k=k,method=m,seed=seed,tpr=bad/10,fpr=good/2,detected=det))
   r=mean(hits)/10;rates.append(r)
   lines.append(f'|{k}|M{m}|{int(m>=2)}|{m%2}|{hits}|{r:.1%}|{mean(fp)/2:.1%}|{len(g)}|')
  a,b,c,d=rates
  detail.append(f'- k={k}，图增益（无边界 / 有边界）为 {(c-a)*100:+.1f} / {(d-b)*100:+.1f} 个百分点。边界增益（无图 / 有图）为 {(b-a)*100:+.1f} / {(d-c)*100:+.1f} 个百分点。交互差为 {(d-c-b+a)*100:+.1f} 个百分点。')
 lines+=['']+detail+['','仅描述此合成套件。候选图可能遗漏已被硬编码替换的真实源格，补齐策略也会影响结果。逐种子与案例见 seed_rates.json。']
 lines.append('\nM3 在两个预算均漏掉 local_constant 和 summary_cap。前者硬编码后真实第二源格脱离候选图，后者对差值施加上限，直接把源格改为 73 未使差值超过 72。')
 (D/'seed_rates.json').write_text(json.dumps(stats,indent=2))
 (D/'v28_a3_multihop_report.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':report(json.loads((D/'multihop_ablation_results.json').read_text()))
