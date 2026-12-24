"""A minimal error-map contract. Use on each complete conversion batch.
Call separately for the two judge batches. Actual workbook layout must be explicit.
Do not infer the layout of arbitrary source workbooks from sheet names.
"""
def judge_batch_errors(expected_tags, converted, errors, baseline, protected):
    """Expected tags are keys of requested files. Converted must be actual LO output keys.
    This helper assumes a separately verified full error census, not a truncated summary.
    A is the reserved prefix of the A* state tags only in judge_v325.score.
    """
    tags=set(expected_tags)
    if not tags or set(converted)!=tags or not isinstance(errors,dict) or not set(errors)<=tags:
        raise ValueError('incomplete or unexpected conversion results')
    if not isinstance(baseline,dict) or not protected or set(baseline)&set(protected):
        raise ValueError('baseline or protection set not verified')
    failed={}
    for tag in sorted(tags):
        observed=errors.get(tag,{})
        expected={} if tag.startswith('A') else baseline
        if not isinstance(observed,dict) or observed!=expected:
            failed[tag]='error map mismatch'
    return failed

def check_build_errors(current,baseline,protected,*,is_astar):
    if type(is_astar)!=bool or not isinstance(current,dict) or not isinstance(baseline,dict):
        raise ValueError('missing error evidence or layout')
    if not is_astar and set(baseline)&set(protected):
        raise ValueError('baseline error intersects task')
    if current!=({} if is_astar else baseline):
        raise ValueError('error map changed')

