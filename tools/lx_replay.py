"""Repeat the exact JVM invocation on tokenized documents. Only counts are logged."""

import json, sys, os, tempfile, subprocess, pathlib
from text_metrics.resource_pool import rp

root = pathlib.Path("/work/data")
for sample in sys.argv[1:]:
    for i, (_, tokens, trees) in enumerate(
        map(json.loads, (root / (sample + ".trees")).open())
    ):
        if len(trees) == len(tokens):
            continue
        with tempfile.NamedTemporaryFile(mode="w") as tmp:
            tmp.write("\n".join(" ".join(t) for t in tokens))
            tmp.flush()
            for repeat in range(2):
                run = subprocess.run(
                    rp.parser()._cmd(tmp.name),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                )
                result = run.stdout.splitlines()
                print(
                    sample,
                    i,
                    repeat,
                    len(tokens),
                    len(trees),
                    sum(t.startswith(b"(") for t in result),
                    run.returncode,
                    int(b"OutOfMemoryError" in run.stdout),
                    flush=True,
                )
