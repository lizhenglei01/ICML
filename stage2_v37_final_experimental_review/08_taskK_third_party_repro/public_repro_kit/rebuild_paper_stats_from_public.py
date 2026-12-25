"""Rebuild the four paper aggregates from a public snapshot only."""
import json
import csv
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path


def read_csv(path):
    with Path(path).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def exact_signflip(values):
    values = [Fraction(x) for x in values]
    observed = abs(sum(values))
    dist = Counter({Fraction(0): 1})
    for x in values:
        nxt = Counter()
        for s, n in dist.items():
            nxt[s + x] += n
            nxt[s - x] += n
        dist = nxt
    return Fraction(sum(n for s, n in dist.items() if abs(s) >= observed), 2 ** len(values))


def by(table, key):
    out = defaultdict(list)
    for row in table:
        out[row[key]].append(row)
    return out


def mean(xs):
    return sum(xs, Fraction(0)) / len(xs)


def rebuild(root):
    base = Path(root) / "stage2_v36_core_science_review"
    oa = read_csv(base / "09_p02_openai_13fam_264/openai_264_unified_slots.csv")
    assert len(oa) == 264 and len({r['id'] for r in oa}) == 264
    for r in oa:
        r['Strict'] = int(r['Strict']); r['FloatTol'] = int(r['FloatTol'])
    assert sum(r['Strict'] for r in oa) == 217
    assert sum(r['FloatTol'] for r in oa) == 226
    fam = by(oa, 'family')
    assert len(fam) == 13
    effects = []
    for rows in fam.values():
        k = Fraction(sum(r['Strict'] for r in rows if r['arm']=='K'), sum(r['arm']=='K' for r in rows))
        u = Fraction(sum(r['Strict'] for r in rows if r['arm']=='U'), sum(r['arm']=='U' for r in rows))
        effects.append(k-u)
    ku_pp = mean(effects) * 100
    ku_p = exact_signflip(effects)
    assert round(float(ku_pp), 4) == 12.1795 and ku_p == Fraction(5,64)
    cu_rows = [r for r in oa if r['arm'] in ('C','U')]
    # Per target, count disagreements between the paired C and U slots.
    pairs = defaultdict(dict)
    for r in cu_rows: pairs[r['task'] + '|' + r['layout']][r['arm']] = r['Strict']
    cu_disagree = sum(v['C'] != v['U'] for v in pairs.values())
    assert len(pairs) == 66 and cu_disagree == 25

    gem = read_csv(base / '02_lineB_gemini_sys2_152/t9a2_gemini_152_slots.csv')
    gem_by_id = {r['id']: r for r in gem}
    assert len(gem_by_id) == 152
    paired = []
    for r in oa:
        if r['batch'] != 'old8': continue
        g = gem_by_id[r['id']]
        if g['infra'] != 'False': continue
        paired.append((r, int(g['New_K4']=='True')))
    assert len(paired) == 146
    assert sum(g for _,g in paired) == 141 and sum(r['Strict'] for r,g in paired) == 124
    pfam = defaultdict(list)
    for r,g in paired: pfam[r['family']].append((r,g))
    assert len(pfam)==8
    geffects=[]
    for rows in pfam.values():
        geffects.append(Fraction(sum(g for r,g in rows),len(rows))-Fraction(sum(r['Strict'] for r,g in rows),len(rows)))
    gap=mean(geffects)*100; gap_p=exact_signflip(geffects)
    assert round(float(gap),4)==12.1354 and gap_p==Fraction(1,64)
    noncomp=sum(g-r['Strict'] for r,g in paired if r['arm']!='C')
    assert noncomp==15 and (sum(g for r,g in paired)-sum(r['Strict'] for r,g in paired))==17

    h=read_csv(base/'11_lineH_semantic_integrity/c66_semantic_audit.csv')
    assert len(h)==66
    retained={lay:sum(int(r['retained']) for r in h if r['layout']==lay) for lay in ('B','A*')}
    assert retained=={'B':189,'A*':143}
    hf=by(h,'family'); heffects=[]
    for rows in hf.values():
        b=Fraction(sum(int(r['retained']) for r in rows if r['layout']=='B'), 6*sum(r['layout']=='B' for r in rows))
        a=Fraction(sum(int(r['retained']) for r in rows if r['layout']=='A*'), 6*sum(r['layout']=='A*' for r in rows))
        heffects.append(a-b)
    hdelta=mean(heffects)*100; hp=exact_signflip(heffects)
    assert len(hf)==13 and round(float(hdelta),4)==-23.0769 and hp==Fraction(5,1024)

    krows=read_csv(base/'14_2h_K_grader_real_replay/k_gemini166_grader_replay.csv')
    grows=read_csv(base/'07_lineG_grader_and_layout_deep/g1_live303_grader_comparison.csv')
    grader=krows+grows
    locks={r['lock'] for r in grader if r['lock']}
    tiers=[sum(r[name]=='True' for r in grader) for name in ('ValueOnly','StaticStrict','New_K4','New_K6','DomainSafe')]
    readable=sum(r['readable']=='True' for r in grader)
    pure_dynamic=sum(r['New_K4']=='True' and r['StaticStrict']!='True' for r in grader)
    assert len(grader)==469 and len(locks)==469 and readable==458
    assert tiers==[413,401,401,401,401] and pure_dynamic==0
    return {'a_openai':{'families':13,'slots':264,'strict':'217/264','float_tol':'226/264','K_minus_U':f'{float(ku_pp):.4f}pp, exact p={float(ku_p):.6f}','C_U_disagreement':f'{cu_disagree}/66 = {100*cu_disagree/66:.2f}%'},'b_original8_gemini_openai':{'families':8,'slots':146,'gemini':'141/146','openai':'124/146','family_gap':f'{float(gap):.4f}pp, exact p={float(gap_p):.6f}','non_computation_contribution':f'{noncomp}/17 = {100*noncomp/17:.2f}%'},'c_H':{'families':13,'items':198,'B':'189/198','Astar':'143/198','family_delta':f'{float(hdelta):.4f}pp, exact p={float(hp):.10f}'},'d_K':{'locked':len(locks),'readable':readable,'five_tier':tiers,'pure_dynamic_new':pure_dynamic},'model_calls':0,'approved':False,'public_release':'hold','external_model_input':'hold'}

if __name__=='__main__':
    if len(sys.argv)!=2: raise SystemExit('usage: rebuild_paper_stats_from_public.py PUBLIC_SNAPSHOT_ROOT')
    print(json.dumps(rebuild(sys.argv[1]),sort_keys=True,indent=2))
