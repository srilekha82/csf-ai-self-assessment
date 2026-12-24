#!/bin/sh
# Starts the self-assessment on a Mac or Linux. The first start sets up a private Python folder (.venv) here.
#   ./start.sh                    a new assessment
#   ./start.sh model              download the local model, if this version has one
#   ./start.sh status|next|accept <run folder> ...   go on with one (GUIDE.md)
cd "$(dirname "$0")" || exit 1
export PYTHONUTF8=1
if [ ! -x .venv/bin/python ] || [ ! -f .venv/ready ]; then
  found=""
  for p in python3 python3.14 python3.13 python3.12 python3.11 python3.10 python; do
    if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
      found=$p
      break
    fi
  done
  if [ -z "$found" ]; then
    echo "Python 3.10 or later is needed: get it from https://www.python.org/downloads/ and start again."
    exit 1
  fi
  echo "First start: setting up (this needs the internet once)..."
  "$found" -m venv .venv || exit 1
  if ! .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt; then
    echo "The Python libraries could not be installed. Check the internet connection and start again."
    exit 1
  fi
  touch .venv/ready
fi
if [ "$1" = "model" ]; then
  exec .venv/bin/python scripts/local_model.py fetch
fi
[ $# -eq 0 ] && set -- new
exec .venv/bin/python scripts/run.py "$@"
