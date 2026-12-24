from summarize import *
S=read('enron_blind_summary.json');tot=S['totals'];rows=S['rows']
def line(label,d):
 x=tot[d]
 return '|'+label+'|'+'|'.join(str(x[k]) for k in ['workbooks','normalized','pool_nonempty','eligible','attempts','slots','inputs','seconds'])+'|'
def counts(d):
 names={'empty pool':'候选池为空','endpoint':'端点','unsafe/volatile':'不安全或易变公式','shared rebuild':'共享重建失败','joint or exact parity failed':'联合门禁或精确一致性失败','requires two numeric leaves':'数值驱动不足','unsupported dependency':'依赖不支持','unsupported rebuild closure':'重建闭包不支持','contaminated closure':'闭包受污染'}
 return '、'.join(names.get(k,k)+' '+str(n) for k,n in d.items()) or '无'
detail=[]
for k in ('1','2','terminal_only'):
 d=tot[k]
 detail.append('首个拒因按工作簿统计为'+counts(d['first_reject'])+'。按尝试统计为'+counts(d['attempt_rejects'])+'。')
g=[z for x in rows for z in x['gate_evidence']]
Path('taskB_enron_v326_blind_report.md').write_text(f'''# Enron 企业档案 V3.2.6 离线盲测

15 个结构签名来自 **1 家企业档案**（enron_corporate_archive）。严格层成题 {tot['1']['slots']}/15，允许终端回退后成题 {tot['2']['slots']}/15，其中终端新增 {tot['terminal_only']['slots']}。两个步骤覆盖同一批工作簿，不能相加。一个槽位对应两种布局各四种状态，模型答题调用为 0。

## 来源与边界

Hermans 与 Murphy-Hill 的 ICSE 2015 论文配套数据见[作者说明](https://www.felienne.com/archives/3634)与[Figshare 2014 年 v1 注册记录](https://api.datacite.org/dois/10.6084/m9.figshare.1221767.v1)，许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。[FERC 公开历史](https://www.microsoft.com/en-us/download/details.aspx?id=52613)不能消除个人信息风险。Figshare 直连返回 403，实际使用 [rsheets 表格镜像固定提交](https://gitlab.com/rsheets/enron_corpus/-/tree/b26c7bcad107f247f6bc4f4ca5808131a8745ac0/sheets)。镜像自述源于该数据集，未证实与 v1 逐字节一致。作者所述 16,189 份与镜像索引数量不同，覆盖率仅针对本次样本。未获取邮件语料。原始表格、索引和诊断仅私有留存，禁止公开。

## 事前筛选

完整索引 15,929 条，限定 10,000–32,000 字节的镜像 XLSX 并过滤敏感文件名后剩 8,161 条。按索引 MD5 文本的 SHA-256 排序，分五批各 64 份读取。大小与 MD5 均核验通过，SHA-256 去重后 320 份。排除外链或宏 22、单表 78、隐私风险 30、公式不足 155、模板不足 3、深度不足 14，剩 18 份。相同公式模板集合再去掉 1 份，按原顺序锁定前 15 份。其余 2 份从未参与构题。每份至少 2 表、50 公式、5 个相对引用模式和 2 跳直接公式依赖。深度忽略范围引用，跨表数按含感叹号的公式计。结构签名区分工作表尺寸和公式模式，不能保证业务语义独立。镜像原件即 XLSX，双哈希相同，未做本地格式转换。大小窗口及启发式隐私筛查限制代表性。

## 漏斗

|步骤|工作簿|规范化通过|非空池工作簿|候选数|尝试|槽位|状态文件|秒|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
{line('严格','1')}
{line('允许回退','2')}
{line('其中实际回退','terminal_only')}

严格层{detail[0]}

允许回退层{detail[1]}

实际回退子集{detail[2]}

仅严格池为空才进入终端回退。3 份预处理失败在两步均保留。enron_02 严格池有 63 个候选，8 次尝试中 2 次为端点，另 6 次联合门禁失败。其原布局 H 已有 15 个报警，无法满足唯一命中要求。

## 门禁与复查

两步共保留 {len(g)} 条裁判记录，联合通过 {sum(z['joint'] for z in g)} 条。汇总中 gate_evidence 记录两布局 K/U 字节一致性、XML 一致性、H 报警和 U 命中、完整错误映射检查及 H/U 各五场景最大误差。只有两次完整错误普查均通过才标记 error_contract。缺失或空对象表示裁判未到达该项，不能视为零误差。首拒按尝试顺序，未尝试则报告空池或入口错误。耗时含进程、共享锁等待与重算。

协议 SHA-256 为 `{S['freeze']['protocol']}`，冻结清单为 `{S['freeze']['manifest']}`。在无网络命名空间直接执行冻结入口，私有输出目录重定向，种子 731、预算 8，入口与裁判前后哈希见汇总。首次独立查询 LibreOffice 版本未加锁，属于流程偏差。正式运行的版本查询与全部重算均由冻结代码内部持共享锁，未对裁判重复加锁。版本 7.3.7.2。通过 `python3 -B test_taskB_enron_blind.py` 核查记录、门禁及公开字段。隐私检查覆盖路径、常见凭据、邮箱、镜像文件名及人员标识，不能替代原件人工脱敏。
''')
