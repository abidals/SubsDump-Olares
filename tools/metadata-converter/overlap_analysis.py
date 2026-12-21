#!/usr/bin/env python3
"""Phase 0.1: overlap analysis between arabic_metadata.json subscene_ids
and the ZIP filenames in the extracted subtitle tree.

ZIP naming observed:  <dir>_<lang>-<subscene_id>.zip  (e.g. -2015-6_arabic-1948535.zip)
JSON field:           subscene_id (string, e.g. "3873")

Reports:
  - total ZIPs in tree, unique IDs extracted
  - total JSON entries, unique JSON IDs
  - intersection size and coverage percentages (both directions)
  - sample IDs from each side for visual inspection
"""
import json
import os
import re
import sys
from collections import Counter

TREE = "/Users/nateq/Projects/SubsDump/arabic/arabic subtitles"
JSONF = "/Users/nateq/Projects/SubsDump/arabic/arabic_metadata.json"

zip_re = re.compile(r"-(\d+)\.zip$", re.IGNORECASE)

zip_ids = set()
zip_total = 0
unparsed = 0
for dirpath, _dirnames, filenames in os.walk(TREE):
    for fn in filenames:
        if fn.lower().endswith(".zip"):
            zip_total += 1
            m = zip_re.search(fn)
            if m:
                zip_ids.add(int(m.group(1)))
            else:
                unparsed += 1

print(f"tree: {zip_total} zip files, {len(zip_ids)} unique ids parsed, {unparsed} unparsed", flush=True)

with open(JSONF) as f:
    data = json.load(f)

json_ids = set()
for e in data:
    sid = e.get("subscene_id")
    try:
        json_ids.add(int(str(sid).strip()))
    except (TypeError, ValueError):
        pass

print(f"json: {len(data)} entries, {len(json_ids)} unique ids", flush=True)

inter = zip_ids & json_ids
print(f"intersection: {len(inter)} ids", flush=True)
if zip_ids:
    print(f"coverage of tree ZIPs by json: {100.0*len(inter)/len(zip_ids):.1f}%", flush=True)
if json_ids:
    print(f"coverage of json entries matched in tree: {100.0*len(inter)/len(json_ids):.1f}%", flush=True)

print("sample tree ids (sorted):", sorted(zip_ids)[:5], "...", sorted(zip_ids)[-5:], flush=True)
print("sample json ids (sorted):", sorted(json_ids)[:5], "...", sorted(json_ids)[-5:], flush=True)

# distribution of id ranges
if zip_ids:
    zr = (min(zip_ids), max(zip_ids))
else:
    zr = None
if json_ids:
    jr = (min(json_ids), max(json_ids))
else:
    jr = None
print(f"id range tree: {zr}", flush=True)
print(f"id range json: {jr}", flush=True)