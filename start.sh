#!/bin/bash
set -eu
cd "$(dirname "$0")"
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    echo "Install Python 3.11 or 3.12 for macOS from https://www.python.org/downloads/macos/ and run again."
    exit 1
fi
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
if ! cmp -s requirements.txt .venv/installed.txt; then
    .venv/bin/python -m pip install -r requirements.txt
    cp requirements.txt .venv/installed.txt
fi
exec .venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --browser.serverAddress localhost --browser.gatherUsageStats false
