"""Build a self-contained first-install script from the checked-out host app."""
import base64
import hashlib
import io
import sys
import tarfile
from pathlib import Path

host = Path(__file__).resolve().parents[1] / "host"
archive = io.BytesIO()
with tarfile.open(fileobj=archive, mode="w:gz") as tar:
    for source in sorted(host.rglob("*")):
        if source.is_file() and "__pycache__" not in source.parts and source.suffix != ".pyc":
            tar.add(source, arcname=source.relative_to(host), recursive=False)
payload = archive.getvalue()
template = """#!/bin/sh
set -eu
umask 022
command -v ha >/dev/null || { echo 'Open the Home Assistant Terminal and run this installer there.' >&2; exit 1; }
root=/addons
[ -d "$root" ] && [ -w "$root" ] || { echo 'This terminal needs write access to /addons.' >&2; exit 1; }
dest="$root/resident_access"
stage=$(mktemp -d "$root/.resident-access.XXXXXX")
trap 'rm -rf "$stage"' EXIT
base64 -d > "$stage/app.tar.gz" <<'APP_ARCHIVE'
PAYLOAD
APP_ARCHIVE
(cd "$stage" && echo 'DIGEST  app.tar.gz' | sha256sum -c -)
mkdir "$stage/source"
tar -xzf "$stage/app.tar.gz" -C "$stage/source"
if [ -d "$dest" ]; then
    diff -qr "$stage/source" "$dest" >/dev/null || { echo 'A different local copy exists. Your files have been preserved.' >&2; exit 1; }
else
    mv -T "$stage/source" "$dest"
fi
ha store reload
if ! ha apps info local_resident_access >/dev/null 2>&1; then
    ha apps install local_resident_access
fi
echo 'Installed. In Settings > Apps > Resident Access, set Admin passphrase, save and select Start.'
"""
# Replace complete placeholders so archive contents cannot be interpreted as shell.
encoded = base64.encodebytes(payload).decode("ascii").rstrip()
Path(sys.argv[1]).write_text(template.replace("DIGEST", hashlib.sha256(payload).hexdigest()).replace("PAYLOAD", encoded))
