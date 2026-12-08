#!/bin/sh
# Datos sintéticos y perfil efímero. Requiere el entorno Python de Mirror.
set -eu
umask 077
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
demo_dir=$(mktemp -d)
trap 'rm -rf -- "$demo_dir"' EXIT
export MIRROR_DATA_DIR="$demo_dir/data" MIRROR_KEY_DIR="$demo_dir/keys"
mirror() { "${MIRROR_PYTHON:-python3}" "$root/mirror.py" --profile demo "$@"; }
mirror init
mirror import chatgpt "$root/examples/synthetic/chatgpt.json" --consent
mirror import claude "$root/examples/synthetic/claude.json" --consent
mirror import chatgpt "$root/examples/synthetic/chatgpt.json" --consent
mirror schedule --hours 24 --start 2026-05-08T12:00:00Z
mirror tick --at 2026-05-08T12:00:00Z
mirror show
mirror tick --at 2026-05-08T12:00:00Z
