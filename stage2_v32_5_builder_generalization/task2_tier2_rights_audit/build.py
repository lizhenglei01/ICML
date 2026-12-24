from metadata import *
import re
checks=json.loads((D/'checks.json').read_text())
a=['C059','C033']
b=['C018','C061','C030','C040','C057','C065','C055','C046','C054']
selection=a+b[:8]
signals={
'C014':('Yahoo Finance: Historical stock price data and market validation','年报、Yahoo Finance、Screener.in 和指数行情。须确认行情与同业数据许可。'),
'C018':('Simpson Manufacturing business valuation','仅标题。树含 Price_log 和 Comps_List，须说明价格及可比数据来源。'),
'C020':('Yahoo Finance (prices, betas)','10-K 与 Yahoo Finance 价格及贝塔混用，需核行情许可。'),
'C030':('UltraTech\'s statutory disclosures, annual reports and investor','公司公告、年报及预测假设。补核来源与免责声明。'),
'C032':('Data availability and redistribution','年报、ChinaBond、Damodaran 与 Yahoo Finance。另见数据说明，须分清模型与受限来源。'),
'C033':('official SEC EDGAR 10-K and 10-Q filings','SEC 申报为历史数据，MKT 为基准。申请限定申报与自建模型，确认行情可剔除及文件名署名处理。'),
'C035':('STOXX 600, Bloomberg proxy','自建模型和年报，贝塔标注 Bloomberg proxy。先澄清是否使用商业终端数据。'),
'C038':('market data and peer multiples: stockanalysis.com','同业行情来自 StockAnalysis，另有 Yahoo 实时校验。先核使用条款。'),
'C040':('It collects historical financials','历史数据与 DCF 预测，需补历史数据提供方。'),
'C045':('Dated comments and activity across videos','YouTube 用户评论、健康产品讨论和 Keepa 数据。须确认 V1 表与评论数据隔离及平台许可。'),
'C046':('Full historical numbers derived from Mercedes-Benz Annual Report 2024','年报与预测模型。README 文件名与树不同，确认版本。'),
'C054':('This Excel-based DCF model provides an intrinsic valuation of Google','DCF 预测，未识别基础数据来源。需补权利人及数据出处，体量最小。'),
'C055':('built straight from its SEC filings','SEC 6-K 披露与独立分析。确认可用字段及引用方式。'),
'C057':('comparative financial statement analysis of Engro Fertilizers Limited','公司比较与风险收益分析，需补报表及收益数据出处。'),
'C059':('Dino Polska S.A. Annual Reports (2021–2024)','年报、同业年报与 GPW 公司简介。教材基准仅作比较，确认引用范围与文件名后缀。'),
'C061':('Company Annual Reports','公司年报、合并报表与自建分析。确认汇编数据使用范围。'),
'C065':('I write independent equity research','独立估值，PLTR 子说明提及 Excel，需确认市场价格来源。')}
out=[]
for i,r in rows.items():
 c=checks[i];x=ev[i];n=size(i);quote,note=signals[i]
 assert c['license_match'] and c['readme_match'] and quote in x['readme'],i
 paths=[p for p,s in c['workbooks'] if s==n];assert len(paths)==1,i
 z={k:r[k] for k in ['candidate_id','repo','merged_family_id','repo_license_spdx','pinned_commit','sealed_sha256']}
 lic=x['license'];mit=i!='C054'
 line=lic.splitlines()[2] if mit else 'Copyright [yyyy] [name of copyright owner]'
 assert line in lic
 link='https://github.com/'+r['repo']+'/blob/'+r['pinned_commit']+'/'
 extra={'C032':('data/README.md','No ownership of third-party source material is claimed.'),'C065':('PLTR/README.md','a bottom-up operating model built in Excel')}.get(i)
 z.update(xlsx_size_bytes=n,size_class='substantial' if n>=100000 else 'small',tree_xlsx_count=len(c['workbooks']),size_matched_path=paths[0],tree_status='success_after_403' if 403 in c['tree'] else 'success',tree_http_history=','.join(map(str,c['tree'])),readme_mentions_workbook=bool(re.search(r'(?i)\b(?:workbooks?|excel|xlsx)\b',x['readme'])),third_party_data_signal=note,pii_privacy_risk='high' if i=='C045' else 'low',license_copyright_holder=line[19:] if mit else 'unknown (template only)',license_excerpt=line,readme_excerpt=quote,license_url=link+'LICENSE',readme_url=link+'README.md',additional_readme_url=link+extra[0] if extra else '',additional_excerpt=extra[1] if extra else '',recommended_next_batch_rank='Batch-2A' if i in a else 'Batch-2B' if i in b else 'Hold',application_order=selection.index(i)+1 if i in selection else '',internal_processing='pending_approval',external_model_input='hold',public_release='hold')
 out.append(z)
save('tier2_17_deep_audit.json',out)
with (D/'tier2_17_deep_audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,out[0]);w.writeheader();w.writerows(out)
idx={z['candidate_id']:z for z in out}
save('next_batch_application_queue.json',dict(actual_unsealing_count=0,model_calls=0,external_model_input='hold',public_release='hold',scope='application_only',queue=[idx[i] for i in selection],reserve=['C054'],hold=[i for i in rows if i not in a+b]))
md="""# Tier-2 冷启动申请建议

17/17 仓已核验。建议先申请 **C059、C033**，再按表中次序向 8 家补询。2A 共 2 家，2B 共 9 家（含候补 C054），暂缓 6 家。全部仅供申请，内部处理待批，外部模型输入和公开发布各自保持 hold。

|顺序|候选|分组|字节|树中 XLSX|证据与待确认事项|
|---:|---|---|---:|---:|---|
"""
for i in selection+['C054']+[j for j in rows if j not in a+b]:
 z=idx[i]
 md+=f"|{z['application_order'] or '—'}|[{i}]({z['readme_url']})|{z['recommended_next_batch_rank']}|{z['xlsx_size_bytes']:,}|{z['tree_xlsx_count']}|{z['third_party_data_signal']}|\n"
md+="""
## 判断依据

按十进制 KB，100,000 字节以上含边界共 2 份，低于该值 15 份。80,000 字节以上含边界共 4 份，按 80 KiB 则 C018 不达标，分组不变。C059 来源描述更完整，排在体量更大的 C033 前。C033 的根说明只泛指其他电子表格，未明确介绍本仓工作簿，需先确认版本。C032 的 [数据说明]("""+idx['C032']['additional_readme_url']+""") 列出第三方行情并说明部分原始资料可能受再分发限制。C045 为仓级隐私预警，无法判断封存表是否含评论。其余 low 仅表示元数据未提示敏感记录。

16 份 MIT、1 份 Apache-2.0。C054 只见版权模板。未在 2A 已核文本中发现禁止再加工的明文。仓库许可证不能单独证明数据、工作簿及第三方资料的使用权。申请须确认内部加工范围、署名和第三方字段处理。补询顺序兼顾体量与来源清晰度。

## 核验边界

经指定代理读取固定提交 LICENSE、根 README 和递归树。34 份原文去首尾空白后与 P0-2 一致。另核 C032 与 C065 的子目录 README。C061 两次 HTTP 403，退避后成功，未确认拒绝原因。checks.json 保存请求结果及树中文件名与大小。根说明提及按 Excel、workbook 或 xlsx 识别。树路径按字节数唯一对应，仅作线索。

登记 SHA-256 用于关联封存清单，未重算文件哈希。仅取文件大小与 stat，before.json 按相对路径摘要索引 222 份元数据。零开封、零模型调用为执行记录，测试复核声明与快照，无法独立追溯进程外访问。复测运行 `python3 -B test_task2_tier2_audit.py`。
"""
(D/'task2_tier2_rights_audit_report.md').write_text(md)
