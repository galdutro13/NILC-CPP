"""Independent JVM diagnostic. Vary lexical ambiguity and length, append sentinel."""

import tempfile, subprocess, time, itertools, sys
from text_metrics.resource_pool import rp

lengths = list(map(int, sys.argv[1:]))
for n in lengths:
    for kind, pattern in enumerate(
        ["O gato viu a casa e o cachorro", "Teste Nome Pessoa Outros"]
    ):
        sentence = " ".join(itertools.islice(itertools.cycle(pattern.split()), n))
        with tempfile.NamedTemporaryFile(mode="w") as f:
            f.write(sentence + "\nUma frase final .")
            f.flush()
            start = time.monotonic()
            p = subprocess.run(
                rp.parser()._cmd(f.name),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            rows = [r for r in p.stdout.splitlines() if r.startswith(b"(")]
            print(
                n,
                kind,
                len(rows),
                int(any(b"final" in r for r in rows)),
                p.returncode,
                int(b"OutOfMemoryError" in p.stdout),
                round(time.monotonic() - start, 2),
                flush=True,
            )
