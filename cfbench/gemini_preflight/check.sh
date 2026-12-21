#!/bin/bash
set -eu
cd /mnt/docker_disk/tmp/data/ICM2027
out=$(realpath -m "$1")
mkdir -p "$out"
exec bwrap --die-with-parent --unshare-net --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --bind "$out" "$out" --clearenv --setenv PATH /home/lzl/.local/bin:/home/lzl/anaconda3/bin:/usr/bin:/bin --setenv HOME /tmp --setenv LANG C.UTF-8 --setenv PYTHONDONTWRITEBYTECODE 1 /home/lzl/anaconda3/bin/python -m cfbench.gemini_preflight.offline "$out"
