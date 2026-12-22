import json, re, sys, os, pathlib, collections

fold = sys.argv[1] if len(sys.argv) > 1 else "official"
d = pathlib.Path(os.environ["D"]) / "data"
got = iter((d / (fold + ".lx")).read_text().splitlines())
count = collections.Counter()
for id, tokens, trees in map(json.loads, (d / (fold + ".trees")).open()):
    assert len(tokens) == len(trees)
    for sent, t in zip(tokens, trees):
        line = next(got)
        actual = line[line.index("(") :]
        expected = re.sub(r" [^() ]+\)", ")", t).replace(" ", "")
        count["total"] += 1
        if expected != actual:
            count["diff"] += 1
            if count["diff"] < 5:
                print(
                    count["total"],
                    len(sent),
                    " ".join(sent)[:90],
                    expected[:115],
                    line[:135],
                    sep="\n",
                )
print(count)
assert next(got, None) is None and count["total"] and not count["diff"]
