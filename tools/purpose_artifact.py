"""Lossless repository storage for the public purpose-analysis JSON.

The tracked gzip archive contains the exact UTF-8 JSON bytes served by the
static build. Local generation also materializes the readable legacy path.
The public path and JSON schema are unchanged; the archive is not published.
"""
import gzip
import io
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PURPOSE_JSON='data/purpose-analysis.json'
PURPOSE_GZIP=PURPOSE_JSON+'.gz'

def gzip_bytes(data):
    out=io.BytesIO()
    # Explicit fixed header: no timestamp, no original filename.
    with gzip.GzipFile(filename='',mode='wb',fileobj=out,compresslevel=9,mtime=0) as f:
        f.write(data)
    return out.getvalue()

def purpose_bytes(root=ROOT):
    return gzip.decompress((Path(root)/PURPOSE_GZIP).read_bytes())

def read_purpose(root=ROOT):
    return json.loads(purpose_bytes(root))

def save_purpose(data,root=ROOT):
    root=Path(root)
    (root/PURPOSE_GZIP).write_bytes(gzip_bytes(data))
    (root/PURPOSE_JSON).write_bytes(data)

def verify_purpose(data,root=ROOT):
    root=Path(root)
    if purpose_bytes(root)!=data:
        raise ValueError('Stale purpose archive')
    # The readable local copy is optional in a clean checkout, but if
    # present it must be exactly the same version.
    raw=root/PURPOSE_JSON
    if raw.is_file() and raw.read_bytes()!=data:
        raise ValueError('Stale local purpose JSON')
