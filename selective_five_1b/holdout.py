"""Sealed before screening, imported only by the one-shot post-freeze evaluation.
These strategies do not receive an oracle, configuration index, or a task identifier.
"""

from .programs import grants, proposals, finish


def run(d, method):
    states = grants(d["claims"])
    if method == "one_missing_at_once":
        # Treat other missing votes as adverse while flipping just one. Never reach joint approval.
        if all(c[3] == "待补" for c in d["claims"]):
            states = [0]
        results = [proposals(d, g) for g in states]
    elif method == "qualifiers_only_mean":
        results = [proposals(d, g, qualifying_peers=True) for g in states]
    elif method == "frozen_competitors":
        # Re-evaluate only the claimant after a grant, leaving rivals at denial values.
        results = [proposals(d, states[0])]
        if len(states) > 1:
            i = d["claims"][0][1]
            final = results[0].copy()
            final[i] = proposals(d, states[1])[i]
            results.append(final)
    else:
        raise ValueError(method)
    return finish(d, results)
