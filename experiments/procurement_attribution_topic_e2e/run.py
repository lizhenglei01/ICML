"""Run the normal topic builder with model responses from isolated sessions."""
import argparse
from pathlib import Path
import time

from multifile_reconstruction.reasoning_graph_mvp.logic_first import (
    attribution_materials, scenario_author, unified_office,
)
from multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_graph import read_json, save_json


def isolated_call(request, directory, *, effort):
    directory = Path(directory)
    save_json(directory / 'request.json', request)
    response = directory / 'session_response.json'
    deadline = time.monotonic() + 900
    while not response.is_file():
        if time.monotonic() > deadline:
            raise TimeoutError(f'Isolated session response did not arrive: {directory}')
        time.sleep(0.5)
    return read_json(response), {'transport': 'isolated-workspace-session', 'requested_effort': effort}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--topic', required=True)
    parser.add_argument('--goal', required=True)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--attempts', type=int, default=1)
    parser.add_argument('--completed-revision', action='store_true')
    args = parser.parse_args()
    scenario_author.call_business = attribution_materials.call_business = isolated_call
    result = unified_office.build(args.topic, args.goal, 3, args.out, seed=args.seed,
                                  attempts=args.attempts, effort='medium', attribution=not args.completed_revision,
                                  attribution_evidence='open-meetings', completed_revision=args.completed_revision)
    print(result, flush=True)
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
