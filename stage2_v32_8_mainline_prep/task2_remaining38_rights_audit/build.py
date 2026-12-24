from base import *
http=json.load(open('http.json'))|json.load(open('extra.json'))
tree=json.load(open('tree.json'))
history={r['family_id']:r for r in c}
topics="""1 [REDACTED]
3 [REDACTED]
4 [REDACTED]
5 [REDACTED]
7 [REDACTED]
8 [REDACTED]
9 [REDACTED]
10 [REDACTED]
11 [REDACTED]
12 [REDACTED]
13 [REDACTED]
16 [REDACTED]
17 [REDACTED]
18 [REDACTED]
19 [REDACTED]
20 [REDACTED]
21 [REDACTED]
22 [REDACTED]
23 [REDACTED]
25 [REDACTED]
26 [REDACTED]
27 [REDACTED]
28 [REDACTED]
29 [REDACTED]
30 [REDACTED]
31 [REDACTED]
33 [REDACTED]
34 [REDACTED]
35 [REDACTED]
36 [REDACTED]
38 [REDACTED]
39 [REDACTED]
44 [REDACTED]
45 [REDACTED]
46 [REDACTED]
48 [REDACTED]
49 [REDACTED]
51 [REDACTED]
53 [REDACTED]
54 [REDACTED]
55 [REDACTED]
57 [REDACTED]
58 [REDACTED]"""
titles={int(x.split()[0]):x.split(' ',1)[1] for x in topics.splitlines()}
def item(r):
 i=r['file_id']; n=int(i[4:]); h=http[i];p=history.get(i,{})
 mit=n in [26,28,36]
 tier='Batch-3B' if mit else {30:'Restrictive',39:'Restrictive',54:'Hold'}.get(n,'No-License')
 basis={30:'保留所有权利，仅供学术作品集审阅，复制、修改、再分发或商用需书面许可',39:'README 同列 MIT 与非商教育署名条件，冲突待澄清',54:'README 声称 MIT，根 LICENSE 404，待核完整条款与适用范围'}.get(n,'MIT 正文，保留版权和许可通知，未单独确认工作簿与数据授权' if mit else '根 LICENSE 404，未核实宽松授权')
 missing=h['README.md'][-1]!=200
 risk={26:'核实聚合财报和行情使用条款，教育用途说明待核',28:'多平台数据与第三方模板，须确认实际嵌入范围和授权',36:'较低，核实发行人披露及模型授权',53:'商业终端核对声明，未转载说法未经表内核验',54:'第三方 API 数据与文本授权待核',35:'终端为否定提及，其他来源待核'}.get(n,'来源未知' if missing else '财务及行情来源与再利用权待核')
 root='repo_'+i+'/'+r['commit']+'/'
 return dict(merged_family_id=r['merged_family_id'],merged_rep=r['merged_rep'],candidate_id=i,repo='repo_'+i,filename=r['filename'],bytes=size(r),ge_80KB=size(r)>=80000,commit=r['commit'],spdx='MIT' if mit else 'NOASSERTION',license_summary=basis,readme_summary=titles[n],privacy_risk='未知，缺 README' if missing else '元数据低风险，表内未知',third_party_risk=risk,tier=tier,external_model_input='hold',public_release='hold',internal_processing='sealed_pending',taskD_license_http=p.get('github_license_http',''),taskD_readme_http=p.get('readme_http',''),taskD_spdx=p.get('license_spdx',''),registry_license_http=r['license_http'],registry_repo_http=r['repo_http'],tree_http=tree.get(i,''),license_url=root+'LICENSE',readme_url=root+'README.md',license_http=h['LICENSE'][-1],readme_http=h['README.md'][-1],checked_utc=h['utc'])
allitems=[item(r) for r in a if r['merged_family_id'] not in old]
result=[]
for f in sorted({x['merged_family_id'] for x in allitems}):
 group=[x for x in allitems if x['merged_family_id']==f]
 rep=next((x for x in group if x['merged_rep']=='gemini_c:'+x['candidate_id']),group[0])
 result.append(dict(rep,other_members=[x for x in group if x!=rep]))
def dump(name,data):Path(name+'.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def count(k):return dict(collections.Counter(x[k] for x in result))
meta=dict(previous=sorted(old),families=38,total=60,files=len(allitems),threshold_bytes=80000,ge_threshold=sum(x['ge_80KB'] for x in result),spdx_counts=count('spdx'),tiers=count('tier'),workbooks_opened=0,model_calls=0,external_model_input='hold',public_release='hold')
dump('remaining38_rights_audit',dict(summary=meta,rows=result))
with open('remaining38_rights_audit.csv','w',encoding='utf-8-sig',newline='') as w:
 writer=csv.DictWriter(w,fieldnames=result[0]);writer.writeheader()
 for x in result:writer.writerow(dict(x,other_members=json.dumps(x['other_members'],ensure_ascii=False)))
queue=[dict(rank=j+1,**{k:x[k] for k in ['merged_family_id','candidate_id','repo','bytes','spdx','third_party_risk','external_model_input','public_release','internal_processing']}) for j,x in enumerate(sorted([x for x in result if x['tier']=='Batch-3B'],key=lambda x:['F063','F061','F062'].index(x['merged_family_id'])))]
dump('batch3_application_queue',dict(summary=meta,purpose='仅供申请复核，按来源清晰度排序，无开封授权',**{'Batch-3A':[],'Batch-3B':queue,'excluded':[x['merged_family_id'] for x in result if x['tier'] not in ['Batch-3A','Batch-3B']]}))
print(meta)
print([(x['candidate_id'],x['tier']) for x in result if x['bytes']>=80000])
report="""# 剩余 38 族许可与体量快筛

**Batch-3A 为空，合计 0 字节。** 38 个本地代表中 15 个达到 80,000 字节，其中 13 个未核实授权，2 个受限。改用 81,920 字节仅减少 F103，队列不变。零开表，零模型调用。所有文件保持封存，external_model_input 与 public_release 均为 hold。

## 申请建议

仅 3 个代表有明确 MIT 正文，全部低于门槛。按来源清晰度排列 Batch-3B，优先核实工作簿、数据和模板权利。

|顺序|合并族|本地代表|字节|复核重点|
|---|---|---|---:|---|
"""
for x in queue:report+=f"|{x['rank']}|{x['merged_family_id']}|{x['candidate_id']}|{x['bytes']:,}|{x['third_party_risk']}|\n"
report+="""
## 范围与证据

reconciled_61_families_70_files.csv 的 70 个文件归为 60 个 merged_family_id。扣除 subpool_rights_22_detailed.csv 的 22 族，剩余 38 族、43 个本地文件。登记表的 merged_rep 保留跨池 ID，candidate_id 是本地封存代表。F061 选 src_026，另一个成员 src_019 有 170,124 字节但未证实授权。F065 选 src_020，其余四个成员另列。CSV 与 JSON 的 other_members 保留这五个成员的独立证据。字节数仅通过 os.path.getsize 获取。

历史 coldstart_license_tiers.csv 匹配 39 个文件，许可接口 200/403/404 各 4/8/27 次。逐文件保留历史与修复登记表状态，空值表示无记录。经代理按固定提交请求根 LICENSE 和 README.md，分别为 4/39 和 39/4 次 200/404，无新增 403。对四个 README 缺失仓及 F112 的根目录树查询均返回 200，前四个未见常见 README 或许可文件。404 只说明该路径未取到文件。摘要基于项目说明与关键词，不保证覆盖所有条款、隐私或第三方来源。

代表许可为 MIT 3、NOASSERTION 35。后者含 No-License 32、Restrictive 2、Hold 1。F106 明确保留权利，F112 的 MIT 表述与非商教育限制冲突，F118 只有 README 声称 MIT，完整条款待核。F117 提到 商业终端 核对且声明未转载。仓库许可不能单独证明第三方数据授权。

## 逐族结果

|合并族|本地代表|仓库|字节|SPDX|分级|
|---|---|---|---:|---|---|
"""
for x in result:report+=f"|{x['merged_family_id']}|{x['candidate_id']}|{x['repo']}/{x['commit']}|{x['bytes']:,}|{x['spdx']}|{x['tier']}|\n"
Path('task2_remaining38_audit_report.md').write_text(report)
