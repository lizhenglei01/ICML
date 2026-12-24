from pathlib import Path
from collections import Counter
import json,sys,hashlib
def summarize(r):
    attempts=r['attempts']
    def reason(x):
        msg=x.get('reject')
        if not msg:return 'selected' if x.get('target')==r.get('selected') and r.get('selected') else 'unclassified'
        if msg in ('endpoint','contaminated closure','unsupported rebuild closure','joint or exact parity failed'):return msg
        if msg.startswith('requires two numeric leaves'):return 'drivers'
        if msg.startswith('shared rebuild:'):
            det=str(x.get('detail','')).lower()
            if 'unverified series' in det:return 'rebuild_unverified_series'
            if 'error contamination' in det:return 'rebuild_contamination'
            return 'other_rebuild'
        return 'other'
    assert type(r['H_alarms'])==int and r['H_alarms']>=0 and type(r['eligible'])==int
    assert len(attempts)<=min(r['eligible'],8)
    selected=bool(r['selected'])
    assert len(r['items'])==(8 if selected else 0)
    reasons=Counter(reason(t) for t in attempts)
    assert reasons['selected']==int(selected) and not reasons['unclassified']
    return dict(eligible=r['eligible'],strict_count=r['strict_count'],terminal_fallback=r['terminal_fallback'],
                attempts=len(attempts),unattempted=r['eligible']-len(attempts),
                attempt_reasons=dict(reasons),H_alarms=r['H_alarms'],selected=selected,slots=len(r['items']))
