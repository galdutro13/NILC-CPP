"""Create public, aggregate metadata for the complete reference execution."""

import pathlib, json, os, statistics, hashlib
import pyarrow.parquet as pq

root = pathlib.Path(os.environ["D"])
state = root / "state"
data = root / "data"
dataset = data / (
    "holdout.parquet" if os.getenv("CAMPAIGN") == "holdout" else "reserve.parquet"
)
keys = pq.read_table(dataset, columns=["document_id"])[0].to_pylist()
tag = os.getenv("CAMPAIGN", "validation")
result = data / (tag + ".ref")
rows = [json.loads(line) for line in result.open()]
assert len(rows) == len(set(keys)) == len(keys) == 5000
assert {r["id"] for r in rows} == set(keys)
start, end = [int((state / (tag + "." + s)).read_text()) for s in ("start", "end")]
usage = (state / (tag + ".usage")).read_text().splitlines()
time = [r["seconds"] for r in rows]
report = dict(
    input_sha256=hashlib.file_digest(dataset.open("rb"), "sha256").hexdigest(),
    reference_sha256=hashlib.file_digest(result.open("rb"), "sha256").hexdigest(),
    count=len(keys),
    error_count=sum("error" in r for r in rows),
    workers=12,
    start=start,
    end=end,
    wall_s=end - start,
    docs_s=len(keys) / (end - start),
    adapter_input_bytes=dataset.stat().st_size,
    output_json_bytes=result.stat().st_size,
    sampled_cgroup_peak_bytes=max(int(l) for l in usage if l.isdigit()),
    sampled_cgroup_cpu_s=max(
        int(l.split()[1]) for l in usage if l.startswith("usage_usec ")
    )
    / 1e6,
    worker_s_median=statistics.median(time),
    worker_s_p95=statistics.quantiles(time, n=100, method="inclusive")[94],
    worker_s_max=max(time),
)
print(json.dumps(report, indent=2))
