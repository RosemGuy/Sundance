#!/usr/bin/env python3
"""fwkeys.py BUILD IMAGE...: prints "IMAGE IVKEY" for the 5s, from the public key list Legacy iOS Kit uses. No keys are kept in this repository.
IMAGE is iBSS, iBEC... for iPhone6,1 (n51), iBSS.n53... for iPhone6,2."""
import json, sys, urllib.request
U = "https://raw.githubusercontent.com/LukeZGD/Legacy-iOS-Kit-Keys/033cbc09511de587e1ea4255e26662be543cbb51/%s/%s/index.html"
build, *images = sys.argv[1:]
lists = {}
for i in images:
    name, _, board = i.partition("."); model, other = ("iPhone6,2", "n51") if board == "n53" else ("iPhone6,1", "n53")
    if model not in lists: lists[model] = json.load(urllib.request.urlopen(U % (model, build), timeout=30))["keys"]
    k = [k["iv"] + k["key"] for k in lists[model] if k["image"] == name and other not in k["filename"]]
    if not k or len(k[0]) != 96: sys.exit(f"no key for {i} in {build}")
    print(i, k[0])
