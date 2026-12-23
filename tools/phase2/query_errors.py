"""Reproduce psycopg's NUL exception in the original and keep evidence by text.

The entry point runs in the original image. Loading the evidence on the host
requires both an unchanged UTF-8 input and a matching original ValueError.
"""

import hashlib
import json

MESSAGE = "A string literal cannot contain NUL (0x00) characters."


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_evidence(source, evidence):
    import pyarrow.parquet as pq

    found = {}
    with open(evidence) as stream:
        for line in stream:
            entry = json.loads(line)
            errors = entry["errors"]
            if not errors or any(v != MESSAGE for v in errors.values()):
                raise ValueError("unexpected query exception")
            if entry["id"] in found:
                raise ValueError("duplicate query evidence")
            found[entry["id"]] = (entry["text_sha256"], set(errors))
    result = {}
    for batch in pq.ParquetFile(source).iter_batches(
        4096, columns=["document_id", "text"], use_threads=False
    ):
        for i, key in enumerate(batch[0].to_pylist()):
            if key in found:
                text = batch[1][i].as_py()
                sha, columns = found[key]
                if "\0" not in text or digest(text) != sha:
                    raise ValueError("NUL or text digest mismatch")
                result[key] = columns
    return result


def capture():
    import contextlib
    import os
    import sys

    import text_metrics as tm
    from numpy.linalg import LinAlgError
    from text_metrics.resource_pool import rp

    metrics = set(sys.argv[1].split(","))
    with open(os.devnull, "w") as sink:
        for line in sys.stdin:
            key, raw = json.loads(line)
            if "\0" not in raw:
                continue
            errors = {}
            rp._unpinned_cache.clear()
            rp.lsa_space()._vector_cache.clear()
            with contextlib.redirect_stdout(sink):
                doc = tm.Text(raw)
                for category in tm.no_palavras_metrics.categories:
                    for metric in category.metrics:
                        name = metric.column_name
                        if name in metrics:
                            try:
                                round(metric.value_for_text(doc), 5)
                            except ValueError as exc:
                                if str(exc) == MESSAGE:
                                    errors[name] = str(exc)
                            except (ZeroDivisionError, LinAlgError):
                                # This sidecar certifies only the error above.
                                # All other outcomes use the original reference.
                                continue
            if errors:
                print(
                    json.dumps(
                        {"id": key, "text_sha256": digest(raw), "errors": errors}
                    ),
                    flush=True,
                )


if __name__ == "__main__":
    capture()
