#!/usr/bin/env python3
"""Write apisjson.org's own APIs.json from apis.yml, which stays the one source.

The spec says a publisher SHOULD serve its index at /.well-known/apis.json (0.24, section 3.1).
apisjson.org served only /apis.yml until 2026-12-18. This writes /.well-known/apis.json and
/apis.json from apis.yml, sets `url` to the well-known location, and refuses to write a document
that does not validate against the current schema. Run it after editing apis.yml.

    python3 scripts/build-self-index.py
"""
import glob
import json
import os
import re
import sys

import jsonschema
import yaml

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    doc = yaml.safe_load(open(os.path.join(SITE, "apis.yml")))
    doc["url"] = "https://apisjson.org/.well-known/apis.json"
    schemas = sorted(glob.glob(os.path.join(SITE, "format", "schema_*.yml")),
                     key=lambda p: [int(x) for x in re.findall(r"\d+", os.path.basename(p))])
    errors = list(jsonschema.Draft202012Validator(yaml.safe_load(open(schemas[-1]))).iter_errors(doc))
    if errors:
        for e in errors[:10]:
            print("invalid:", e.message[:160], "at", "/".join(map(str, e.path)))
        sys.exit(1)
    body = json.dumps(doc, indent=2, ensure_ascii=False, default=str) + "\n"
    for rel in (".well-known/apis.json", "apis.json"):
        path = os.path.join(SITE, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").write(body)
    print("wrote .well-known/apis.json and apis.json (%d APIs, valid against %s)"
          % (len(doc.get("apis") or []), os.path.basename(schemas[-1])))


if __name__ == "__main__":
    main()
