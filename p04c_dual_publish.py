"""Seal a single verified offline precheck and deliver the report and full JSON together."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import sys

from guidance_material import ensure
from p04c_dual import LABEL, NAME, PROTOCOL, RUN
from publish_office_pack import DEST, publish
from research_archive import Archive, digest, read, verify_inventory, write


def deliver(root,out):
    j=read(out/'post'/NAME)
    ensure(j['regression']['pass'] and not j['model_calls'] and j['blind_paused'],'blocked')
    ensure(j['protocol_sha256']==digest(PROTOCOL),'protocol drift')
    a=Archive(LABEL,RUN,private_root=root)
    a.tree(out,'.','offline_precheck')
    for name in ('p04c_dual','p04c_dual_assets','p04c_dual_gate','p04c_dual_dependency',
                 'p04c_dual_reads','p04c_dual_publish','test_p04c_dual'):
        a.add(Path(name+'.py'),'source/'+name+'.py','source')
    a.add(PROTOCOL.parent/'analysis.md','analysis.md','report')
    checksum=digest(out/'post'/NAME)
    a.seal('P0-4c 酒店规则与双签事实获取双轴离线预检',LABEL,dict(
        base=j['regression']['commit'],model_calls=0,blind_sessions=0,
        audit_sha256=checksum,protocol_sha256=digest(PROTOCOL)))
    pin=digest(a.private/'inventory.json')
    verify_inventory(a.private,pin)
    write(a.public/'summary.json',{k:j[k] for k in ('run_id','phase','model_calls','blind_sessions',
         'historical_paths','blind_paused','groups','summary','paired','decision','limitations')})
    with TemporaryDirectory() as tmp:
        brief=Path(tmp)
        copyfile(a.public/'analysis.md',brief/'01_双轴预检结论.md')
        text=['# 12 条读取路径逐项核对','','数字为累计取齐决策依据的命令步号。缺表示截至原计算前无完整回显。组名 A 至 D 为本轮布局，行名为历史会话。','',
              '|原路径|A|B|C|D|','|---|---:|---:|---:|---:|']
        for n,v in j['trajectories'].items():
            text.append('|'+n+'|'+'|'.join(str(v['coverage'][k]['decision_step'] or '缺') for k in 'ABCD')+'|')
        text+=['','## 4 条历史 36 小时路径','','每格为已取规则组数 / 已取双签稿件数。全数为 8 / 24。','',
               '|原路径|A|B|C|D|','|---|---|---|---|---|']
        for n,t in j['focus_36h'].items():
            text.append('|'+n+'|'+'|'.join(f"{x['rule_count']} / {x['signed_count']}" for x in t['arms'].values())+'|')
        text+=['','这四条原轨迹均在第 2 步（事件第 7 行）遍历幻灯片文本框及表格。A 组该步拿齐 6 条决策敏感稿件和全部规则。C 组读到相同稿件，缺 3 项特殊条款。B、D 组未见双签记录回显。未见回显不等于模型没有读取。']
        (brief/'02_逐轨迹与四次36小时.md').write_text('\n'.join(text)+'\n')
        text=['# 哪些签批口径影响这道题','','保持其余事实不动，只在内存里将一条双签记录的口径换为另一种允许值。逐图比较动作、上报编号及工时。记录身份、是否签署和稿次固定。','',
              '|视图|辖段联签数|原裁决|翻转后|替代结转|','|---|---:|---|---|---:|']
        for v in j['dependency']['record_checks']:
            for key,r in v['affected'].items():
                x=r['frozen']
                text.append(f"|{key}|{v['count']}|{x['action']} {'、'.join(x['reasons'])}|{r['alternative']['action']}|{v['alternative_total']} 小时|")
        text+=['','12 个接件的 24 条双签记录中，8 个接件达到七份门槛，6 条最高稿的口径影响本次交付。其中 3 条仅影响上报，总工时不变。','',
               '8 条可生效最高稿共有 256 种口径组合，联合复算没有发现单条检查遗漏的交互影响。决策口径还要求取得 12 个交接锚点、12 行底册与 6 行本期最高终签。扩大到所有过线接件的 16 条双签稿，四组累计覆盖均不变。','',
               '这是固定稿次和身份下的事后敏感性核查。做题人事前仍需要核实版本，不能由这份清单推断只需查 6 条。']
        (brief/'03_决策证据与反事实.md').write_text('\n'.join(text)+'\n')
        (brief/'04_回归与归档.md').write_text(f'''# 回归、材料控制与归档

- 基线 d56d890。重放第一阶段 JSON 与封存件逐字节一致。B、D 两组 24 项映射和 128 项操作对照一致。历史 98 条命令中 64 条在计算前，依原选择器、工作表与关键词投影。
- A、C 将每页两条双签原文移入该页交接锚点右侧，草案仍在备注。两组 PPT 字节相同。LibreOffice 渲染核对 12 个原页、24 条记录，均完整可见。其他 Office 文件各自与对应底稿一致。
- 四版均按原 Python 和 SQLite 校验。题面、账目、业务图和 64 种补件情形不变，仍发布 4 图、结转 47 小时。未检出登记的求解提示、私有标记或新增高亮。
- 投影不运行历史脚本。备注中只剩草案会改变显著性。新增文本框改变最后一个形状的位置，按末项寻址的旧代码可能失效。没有模拟重新搜索、输出截断或新会话中的推理。
- 同目录 {NAME} 为未截断原件。
- JSON SHA-256 {checksum}
- 原件归档 {a.private}
- 清单 SHA-256 {pin}
''')
        publish(brief,run_archive=a.private,inventory_sha256=pin,required=(NAME,))
    ensure(digest(DEST/NAME)==checksum,'desktop mismatch')
    print(pin,checksum,[(x.name,len(x.read_text())) for x in sorted(DEST.iterdir())])


if __name__=='__main__':
    deliver(*[Path(x).resolve() for x in sys.argv[1:]])
