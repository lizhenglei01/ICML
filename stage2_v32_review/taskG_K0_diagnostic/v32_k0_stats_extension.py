"""Offline paired contrasts for the K0 healthy-with-location-hint condition."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable

@dataclass(frozen=True)
class Contrast:
    metric: str
    k: float
    u: float
    k0: float
    h: float
    k_minus_u: float
    k0_minus_h: float
    paired_difference: float

def paired_contrasts(rows: Iterable[dict[str, float]], metrics: Iterable[str]) -> list[Contrast]:
    """Compute per-metric paired contrasts; values are rates/scores on a shared scale."""
    out=[]
    for metric in metrics:
        vals=[r for r in rows if all(k in r and r[k] is not None for k in (f'K_{metric}',f'U_{metric}',f'K0_{metric}',f'H_{metric}'))]
        if not vals: continue
        k=sum(float(r[f'K_{metric}']) for r in vals)/len(vals)
        u=sum(float(r[f'U_{metric}']) for r in vals)/len(vals)
        k0=sum(float(r[f'K0_{metric}']) for r in vals)/len(vals)
        h=sum(float(r[f'H_{metric}']) for r in vals)/len(vals)
        ku=k-u; kh=k0-h
        out.append(Contrast(metric,k,u,k0,h,ku,kh,ku-kh))
    return out

def summarize(rows: Iterable[dict[str,float]], metrics: Iterable[str]) -> dict:
    return {'n': len(list(rows)), 'contrasts': [c.__dict__ for c in paired_contrasts(rows, metrics)]}

if __name__ == '__main__':
    sample=[{'K_bad_edit':.4,'U_bad_edit':.1,'K0_bad_edit':.2,'H_bad_edit':.05}]
    c=paired_contrasts(sample,['bad_edit'])[0]
    assert (c.k_minus_u,c.k0_minus_h,c.paired_difference)==(.30000000000000004,.15000000000000002,.15000000000000002)
    print('synthetic paired-contrast check: PASS')
