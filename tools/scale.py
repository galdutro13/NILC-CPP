"""Run paired native scaling trials on one fixed prefix of shuffled reserve."""

import argparse, csv, hashlib, json, os, pathlib, random, subprocess, time
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("tag")
p.add_argument("--size", type=int, default=256)
p.add_argument("--repeat", type=int, default=3)
p.add_argument(
    "--profiles", nargs="+", choices=["core", "full"], default=["core", "full"]
)
p.add_argument("--threads", type=int, nargs="+", default=[1, 2, 4, 8, 16, 28])
p.add_argument("--batches", type=int, nargs="+", default=[512])
p.add_argument("--prefetch", type=int, nargs="+", choices=[0, 1], default=[1])
args = p.parse_args()
root = pathlib.Path(os.environ["D"])
data = root / "data"
state = root / "state"
assert args.tag.isalnum() and 0 < args.size <= 5000 and args.repeat > 0
src = data / "reserve.parquet"
digest = next(
    l.split()[2] for l in open("reports/folds.txt") if l.startswith("reserve ")
)
assert hashlib.file_digest(src.open("rb"), "sha256").hexdigest() == digest
sample = pq.read_table(src, use_threads=False).slice(0, args.size)
file = data / (args.tag + ".parquet")
if not file.exists():
    pq.write_table(sample, file, row_group_size=512, compression="zstd")
assert sample.equals(pq.read_table(file))
report = pathlib.Path("reports") / (args.tag + ".csv")
exe = root / "build/nilc-cpp"


def signature():
    return hashlib.file_digest(exe.open("rb"), "sha256").hexdigest()


binary = signature()
fields = "binary run profile repeat threads batch prefetch docs wall_s docs_s rss_KiB user_s system_s bytes".split()
done = set()
base = {}
if report.exists():
    for row in csv.DictReader(report.open()):
        assert binary == row["binary"]
        done.add(
            (
                row["profile"],
                *(int(row[k]) for k in ("repeat", "threads", "batch", "prefetch")),
            )
        )
        base.setdefault(row["profile"], data / (row["run"] + ".out"))


def equal(a, b):
    assert a.schema == b.schema and a.num_rows == b.num_rows
    for x, y in zip(a.columns, b.columns):
        if x.equals(y):
            continue
        assert pc.is_null(x).equals(pc.is_null(y))
        assert pc.all(
            pc.or_(pc.equal(x, y), pc.and_(pc.is_nan(x), pc.is_nan(y)))
        ).as_py()


jobs = [
    (profile, r, t, b, f)
    for profile in args.profiles
    for r in range(args.repeat)
    for t in args.threads
    for b in args.batches
    for f in args.prefetch
]
random.Random(42).shuffle(jobs)
for job in jobs:
    if job in done:
        continue
    assert signature() == binary
    budget = int((state / "start").read_text()) + 172800 - int(time.time()) - 300
    if budget <= 0:
        raise SystemExit("time limit")
    profile, r, t, b, f = job
    with (state / (args.tag + ".timing")).open("a") as log:
        print(job, file=log, flush=True)
        run = subprocess.check_output(
            [
                "timeout",
                str(budget),
                "bash",
                "tools/bench.sh",
                args.tag,
                profile,
                str(t),
                "--batch-size",
                str(b),
                "--prefetch",
                str(f),
            ],
            env=dict(os.environ, NILC_TIMING="1"),
            text=True,
            stderr=log,
        ).strip()
    output = pathlib.Path(run)
    table = pq.read_table(output, use_threads=False)
    assert table[0].equals(sample["document_id"])
    assert table.column_names[1:] == sorted(
        pathlib.Path("tools/" + ("core" if profile == "core" else "profile"))
        .read_text()
        .strip()
        .split(",")
    )
    if profile in base:
        equal(table, pq.read_table(base[profile], use_threads=False))
    else:
        base[profile] = output
    name = output.stem
    wall, rss, user, system = (state / (name + ".time")).read_text().split()
    line = [
        binary,
        name,
        *job,
        len(sample),
        wall,
        len(sample) / float(wall),
        rss,
        user,
        system,
        output.stat().st_size,
    ]
    with report.open("a") as dest:
        w = csv.writer(dest, lineterminator="\n")
        if not dest.tell():
            w.writerow(fields)
        w.writerow(line)
    print(name, wall, flush=True)
