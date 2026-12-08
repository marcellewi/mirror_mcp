#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
runtime=${MIRROR_VENV:-.venv}
if [ ! -x "$runtime/bin/python" ]; then
    "${MIRROR_PYTHON:-python3}" -m venv "$runtime"
fi
if ! "$runtime/bin/python" -c 'from importlib.metadata import version; import sys; sys.exit(version("cryptography") != "50.0.0")' 2>/dev/null; then
    "$runtime/bin/python" -m pip install --disable-pip-version-check -r requirements.txt >&2
fi
exec "$runtime/bin/python" mirror.py --profile "${MIRROR_PROFILE:-personal}" desk --interval "${MIRROR_INTERVAL:-15}"
