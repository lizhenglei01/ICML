import sys
import json
import platform
import hashlib
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

base = Path(__file__).resolve().parent
files = {n:base/n for n in ['offline_check.py','synthetic.py','sanitized_schema.json','fingerprints.py']}
files.update(python=Path(sys.executable), zipfile=Path(zipfile.__file__), ElementTree=Path(ET.__file__))
print(json.dumps(dict(runtime=platform.python_version(), third_party=[],
                      sha256={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in files.items()}),indent=2))
