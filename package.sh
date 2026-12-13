#!/bin/bash
set -eu
cd "$(dirname "$0")"
.venv/bin/python - <<'PY'
from zipfile import ZipFile, ZIP_DEFLATED
with ZipFile("../Bellhaven_Submission.zip", "w", ZIP_DEFLATED) as out:
    for name in ("app.py","sources.py","matching.py","pipeline.py","start.sh","requirements.txt","README.md","crontab.example",".gitignore"):
        out.write(name, "Bellhaven/"+name)
print("Created Bellhaven_Submission.zip in the parent directory.")
PY
