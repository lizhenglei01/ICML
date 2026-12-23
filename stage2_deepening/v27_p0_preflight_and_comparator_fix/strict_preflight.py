import json
from pathlib import Path
from openpyxl import load_workbook

REQUIRED=('health_swap','irrelevant_coordinate','wrong_approval_object','empty_probe_set','comment_change','sheet_state_change','out_of_bounds_cell','quoted_formula','negative_log')

def strict_preflight(checks, rule_records=None, target_key=None, sample_xlsx=None, target_sheet=None, target_cell=None):
    failures=[]
    if not isinstance(checks,(list,tuple)) or len(checks)==0: return {'status':'FAILED','failures':['empty_or_invalid_checks']}
    seen=set()
    for item in checks:
        if not isinstance(item,dict) or not item.get('name') or item.get('name') in seen:
            failures.append('malformed_or_duplicate_check'); continue
        seen.add(item['name'])
        if item.get('status')!='PASS': failures.append(item['name'])
    if seen!=set(REQUIRED): failures.append('required_check_set_mismatch')
    # A supplied sample assertion must agree with the actual XLSX target content.
    # `claimed_state` is healthy iff the actual formula/value equals its declared healthy value.
    for item in checks:
        if isinstance(item,dict) and item.get('name')=='health_swap':
            path=item.get('sample_xlsx',sample_xlsx); sheet=item.get('target_sheet',target_sheet); cell=item.get('target_cell',target_cell)
            if path is None or not sheet or not cell or 'claimed_state' not in item or 'healthy_value' not in item:
                failures.append('health_swap_evidence_missing'); continue
            try:
                wb=load_workbook(Path(path),data_only=False,read_only=True)
                actual=wb[sheet][cell].value; wb.close()
                claimed=item['claimed_state']
                expected=item['healthy_value'] if claimed=='healthy' else item.get('faulty_value') if claimed=='faulty' else object()
                if claimed not in ('healthy','faulty') or actual!=expected: failures.append('health_swap_claim_mismatch')
            except Exception: failures.append('health_swap_evidence_invalid')
    if not isinstance(rule_records,list) or not rule_records: failures.append('missing_rule_records')
    else:
        bad=[r.get('business_key') for r in rule_records if isinstance(r,dict) and r.get('qualified') is False]
        if bad!=[target_key]: failures.append('unique_unqualified_business_key_mismatch')
    return {'status':'FAILED' if failures else 'PASSED','failures':failures}

def audit_session_comment_access(session_jsonl: Path) -> dict:
    evidence=[]
    try: lines=Path(session_jsonl).read_text(encoding='utf-8').splitlines()
    except (OSError,UnicodeError): return {'status':'insufficient_evidence','evidence':[]}
    for line in lines:
        try: rec=json.loads(line)
        except Exception: continue
        if not isinstance(rec,dict) or rec.get('type') not in ('tool_call','command_execution'): continue
        command=rec.get('command')
        output=rec.get('stdout',rec.get('output')); code=rec.get('exit_code')
        if isinstance(command,str) and code==0 and isinstance(output,str) and 'comment' in command.lower() and output.strip(): evidence.append(rec)
    return {'status':'observed' if evidence else 'insufficient_evidence','evidence_count':len(evidence)}
