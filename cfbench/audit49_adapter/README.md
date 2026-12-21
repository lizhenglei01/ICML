# Audit49 Codex task adapter seam

This adapter is intentionally fail-closed. `real_command()` always refuses because neither a documented Codex task command nor a separately scoped authentication broker/service-tool boundary exists. The task process must never receive host auth state or service tools; audit48’s unshared network and absent credential mounts remain in force. Enabling inference requires a separate review and implementation of those boundaries.

`integrate_fake()` claims through audit46’s persistent ledger, stages the frozen audit48 input/prompt, validates a local injected substitute, snapshots the exact `output.xlsx` using audit48’s no-follow receiver, and calls audit48’s unchanged scorer and receipt transaction. Timeout/nonzero exit becomes `unknown`, stops the dispatch gate, and is not automatically retried.

Run the offline contract and ledger rehearsal from any directory:

```sh
python /mnt/docker_disk/tmp/data/ICM2027/cfbench/audit49_adapter/offline_replay.py
```

The script uses temporary directories and a copy-only fake. It does not launch Codex, inspect auth material, use the network, touch the 15-family collection, or alter frozen task data. It checks parameter delivery, event, output path, timeout, fail-closed real invocation, existing score/receipt path, and non-redispatch after unknown state.

## Evidence and remaining preflight

Latest offline replay: `PASS`; five checks passed. It produced one durable audit48 receipt for the copy-only healthy fixture and verified the timeout fixture remained `unknown` with dispatch count 1 and a closed restart gate. No real model call, network request, or credential read occurred.

A real preflight still requires: (1) approved local documentation establishing exact Codex task flags and output behavior, (2) a reviewed scoped authentication broker whose credential channel is outside the model-visible workspace, (3) an explicit narrow service route and observable proof of mounts, writable paths, and tool availability, and (4) session/request telemetry or a service-side counter plus a cancellation policy. Until all are available and separately authorized, real invocation remains disabled.
