"""Generate the form/POS Zipf table from the pinned raw brWaC counts."""

import math
from collections import Counter

HEADER = "#nilc-brwac-v2\t2691373903"


def zipf(lines, expected_total=2691373903):
    counts = Counter()
    for line in lines:
        word, count, tag = line.rstrip("\r\n").split("\t")
        n = int(count)
        if n <= 0:
            raise ValueError("nonpositive brWaC count")
        counts[(word + "_" + tag).lower()] += n
    total = sum(counts.values())
    if total != expected_total:
        raise ValueError("unexpected brWaC count total: %d" % total)
    # Different surface spellings may map to one key. Pool raw observations
    # before scaling, including those whose tag only differs in case.
    return {key: round(math.log10(n * 10**9 / total), 3) for key, n in counts.items()}


def brwac_frequencies(path):
    with open(path, encoding="utf8") as stream:
        return zipf(stream)
