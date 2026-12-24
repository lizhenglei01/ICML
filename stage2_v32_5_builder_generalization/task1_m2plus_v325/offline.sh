#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p private_diag/tmp
touch_lock=${V325_LOCK:-${TMPDIR:-/tmp}/icml_v32_lo.lock}
exec 9>>"$touch_lock"
exec bwrap --unshare-net --ro-bind / / --dev /dev --proc /proc --bind "$PWD" "$PWD" --tmpfs /tmp --bind "$touch_lock" "$touch_lock" --setenv V325_LOCK "$touch_lock" --setenv V325_OFFLINE yes --setenv HOME "$PWD/private_diag" --setenv TMPDIR "$PWD/private_diag/tmp" --setenv XDG_RUNTIME_DIR /tmp --setenv GSETTINGS_BACKEND memory --chdir "$PWD" python3 -B "$@"
