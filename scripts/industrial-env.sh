#!/bin/sh
# Source from the project root. Keep the generated synthetic-demo secret local.
set -eu
mkdir -p .local
if [ -z "${INDUSTRIAL_DB_PASSWORD:-}" ]; then
  INDUSTRIAL_DB_PASSWORD=$(.venv-full/bin/python -B -c '
import os, secrets
from pathlib import Path
p=Path(".local/industrial-db-password")
try:
    fd=os.open(str(p),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f: f.write(secrets.token_hex(24)+"\n")
except FileExistsError:
    pass
password=p.read_text().strip()
if not password or not all(c in "0123456789abcdef" for c in password):
    raise ValueError("Invalid local synthetic database password")
print(password)
')
fi
export INDUSTRIAL_DB_PASSWORD
if [ -z "${INDUSTRIAL_DSN:-}" ]; then
  INDUSTRIAL_DSN="postgresql://industrial:${INDUSTRIAL_DB_PASSWORD}@127.0.0.1:5432/industrial"
fi
export INDUSTRIAL_DSN
