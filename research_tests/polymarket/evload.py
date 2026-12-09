import gzip, json
def load(paths):
    out = {}
    for f in paths.split(",") if isinstance(paths, str) else paths:
        with gzip.open(f, "rt") as fh:
            if f.endswith(".jsonl.gz"):
                for line in fh:
                    if line.strip():
                        e = json.loads(line); out[e["condition"]] = e
            else:
                for e in json.load(fh): out[e["condition"]] = e
    return list(out.values())
