#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p private_diag/tmp
touch_lock=/tmp/icml_v32_lo.lock
exec 9>>"$touch_lock"
exec bwrap --unshare-net --ro-bind / / --dev /dev --proc /proc --bind "$PWD" "$PWD" --tmpfs /tmp --bind /tmp/icml_v32_lo.lock /tmp/icml_v32_lo.lock --setenv V326_OFFLINE yes --setenv HOME "$PWD/private_diag" --setenv TMPDIR "$PWD/private_diag/tmp" --setenv XDG_RUNTIME_DIR /tmp --setenv GSETTINGS_BACKEND memory --chdir "$PWD" python3 -B "$@"
