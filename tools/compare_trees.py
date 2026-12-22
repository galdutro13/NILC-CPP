"""Locate non-identical tree shapes, retaining sensitive diagnostics in scratch."""

import collections, difflib, json, os, pathlib, re, subprocess, sys

root = pathlib.Path(os.environ["D"])
fold = sys.argv[1]
docs = list(map(json.loads, (root / "data" / (fold + ".trees")).open()))
counter = collections.Counter()
trace = root / "state" / (fold + ".trace")
with trace.open("w") as f:
    for idx, (key, sents, gold) in enumerate(docs):
        result = subprocess.run(
            [root / "build/parser", root / "models"],
            text=True,
            input="".join(" ".join(s) + "\n" for s in sents),
            capture_output=True,
            env=dict(os.environ, NILC_LX="1"),
            check=True,
        )
        raw = result.stderr.splitlines()
        assert len(raw) == len(sents), (len(raw), len(sents))
        actual = [a[a.index("(") :] for a in raw]
        expected = [re.sub(r" [^() ]+\)", ")", t).replace(" ", "") for t in gold]
        for op, a, b, c, e in difflib.SequenceMatcher(
            None, expected, actual, autojunk=False
        ).get_opcodes():
            if op == "equal":
                continue
            counter[op] += max(b - a, e - c)
            print(
                idx,
                op,
                a,
                b,
                c,
                e,
                "sizes",
                [
                    (len(sents[k]), raw[k][:13], actual[k].count("("))
                    for k in range(c, min(c + 4, e))
                ],
                "gold",
                [x.count("(") for x in expected[a : min(b, a + 4)]],
                flush=True,
            )
            for k in range(max(b - a, e - c)):
                print(
                    json.dumps(
                        [
                            idx,
                            a + k,
                            c + k,
                            gold[a + k] if a + k < b else None,
                            sents[c + k] if c + k < e else None,
                            raw[c + k] if c + k < e else None,
                        ]
                    ),
                    file=f,
                    flush=True,
                )
print(len(docs), counter)
