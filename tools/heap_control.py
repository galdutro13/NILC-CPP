"""Secondary diagnostic only. Recompute the 6 original LX metrics with more JVM heap."""

import sys, os, json
import text_metrics as tm
from text_metrics.resource_pool import rp
from text_metrics.tools.parse.lxparser import LxParser

old = LxParser._cmd


def larger(self, path):
    cmd = old(self, path)
    assert cmd.count("-Xmx500m") == 1
    cmd[cmd.index("-Xmx500m")] = "-Xmx2048m"
    return cmd


LxParser._cmd = larger
for line in sys.stdin:
    key, text = json.loads(line)
    rp._unpinned_cache.clear()
    doc = tm.Text(text)
    values = {}
    for cat in tm.no_palavras_metrics.categories:
        for metric in cat.metrics:
            if metric.column_name not in (
                "yngve",
                "frazier",
                "min_noun_phrase",
                "max_noun_phrase",
                "mean_noun_phrase",
                "std_noun_phrase",
            ):
                continue
            try:
                values[metric.column_name] = round(metric.value_for_text(doc), 5)
            except ZeroDivisionError:
                values[metric.column_name] = 0
    assert len(values) == 6
    print(
        json.dumps(
            dict(
                id=key,
                values=values,
                trees=len(rp.parse_trees(doc)),
                sentences=len(rp.tokens(doc)),
            ),
            default=float,
        ),
        flush=True,
    )
