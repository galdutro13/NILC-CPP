"""Record partial, retried and failed calls without converting missing values to zero."""

import json
from collections import Counter

from panel import FULL, published, require, same


def lines(path):
    with path.open("rb") as stream:
        for raw in stream:
            if not raw.endswith(b"\n"):
                # An interrupted writer may have a final, incomplete record.
                break
            yield json.loads(raw)


def events(path, wanted, ids):
    """Parse committed records in the output of oracle_progress.py."""
    result = {}
    for uid, event, elapsed, *args in lines(path):
        require(uid in ids, "unexpected reference document")
        if event == "start":
            require(uid not in result, "repeated document in stream")
            result[uid] = {"values": {}, "wait": None, "seconds": 0.0, "done": False}
        row = result[uid]
        require(not row["done"] and elapsed >= row["seconds"], "events out of order")
        row["seconds"] = elapsed
        if event == "begin":
            (name,) = args
            require(
                row["wait"] is None and name in wanted and name not in row["values"],
                "unexpected reference metric",
            )
            row["wait"] = name
        elif event == "value":
            name, value = args
            require(row["wait"] == name and name in wanted, "mismatched result")
            row["values"][name] = value
            row["wait"] = None
        elif event == "end":
            require(
                row["values"].keys() == set(wanted) and not row["wait"], "premature end"
            )
            row["done"] = True
        elif event == "error":
            (row["error"],) = args
            row["done"] = True
        else:
            require(event == "start", "unrecognized event")
    return result


class Ledger:
    def __init__(self, meta):
        self.ids = {r["uid"]: r["text_sha"] for r in meta}
        self.attempts = {uid: [] for uid in self.ids}
        self.values = {uid: {} for uid in self.ids}
        self.pending = {uid: {} for uid in self.ids}
        self.repeated = Counter()

    def add(self, uid, label, output, names, status):
        require(uid in self.ids and set(names) <= set(FULL), "unexpected measurement")
        values = output.get("values", {})
        require(set(values) <= set(names), "unexpected returned field")
        if status == 0:
            require(
                "error" in output or len(values) == len(names),
                "incorrectly successful attempt",
            )
        log = self.attempts[uid]
        require(all(row["label"] != label for row in log), "repeated attempt label")
        if "error" in output:
            pending = "document_" + output["error"]
        elif status == 124:
            pending = "timeout"
        elif status == 137:
            pending = "killed"
        else:
            pending = f"interrupted_{status}"
        log.append(
            {
                "label": label,
                "available": len(values),
                "exit": status,
                "begun": output.get("wait"),
                "error": output.get("error"),
                "failed": {k: v for k, v in values.items() if isinstance(v, str)},
            }
        )
        for k in names:
            if k in values:
                v = values[k]
                require(
                    isinstance(v, (str, float, int)) and not isinstance(v, bool),
                    "invalid reference value",
                )
                if k in self.values[uid]:
                    current = self.values[uid][k]
                    if isinstance(v, str) or isinstance(current, str):
                        self.repeated["retry_with_exception"] += 1
                        if isinstance(v, str):
                            continue
                    else:
                        require(
                            same(v, current), f"nonrepeatable numeric result in {k}"
                        )
                        self.repeated["numeric_or_nonfinite"] += 1
                self.values[uid][k] = v
            elif k not in self.values[uid]:
                self.pending[uid][k] = (
                    pending
                    if k == output.get("wait") or "error" in output
                    else "unfinished_" + pending
                )

    def records(self):
        for uid, text_sha in self.ids.items():
            yield {
                "id": uid,
                "text_sha": text_sha,
                "values": self.values[uid],
                "pending": {
                    k: self.pending[uid].get(k, "not_attempted")
                    for k in FULL
                    if k not in self.values[uid]
                },
                "attempts": self.attempts[uid],
            }

    def write(self, path):
        summary = Counter()
        with path.open("x") as file:
            for row in self.records():
                values = row["values"]
                summary["rows"] += 1
                summary["attempted"] += bool(row["attempts"])
                summary["finished"] += len(values) == len(FULL)
                summary["all_finite"] += len(values) == len(FULL) and all(
                    map(published, values.values())
                )
                summary["finite"] += sum(map(published, values.values()))
                summary["exceptions"] += sum(
                    isinstance(v, str) for v in values.values()
                )
                summary["not_completed"] += len(row["pending"])
                summary["nonfinite"] += sum(
                    not isinstance(v, str) and not published(v) for v in values.values()
                )
                file.write(json.dumps(row, separators=(",", ":")) + "\n")
        return dict(summary, **self.repeated)
