"""Exercise the unmodified NILC-Metrix span metrics on analytical vectors.

Use inside the reference image. The fake resource pool deliberately fixes
segmentation and one word vector per sentence. No corpus scores come from it.
"""

import json
from decimal import Decimal, localcontext
from itertools import product

import numpy as np
from text_metrics.metrics.lsa import LsaSpanMean, LsaSpanStd, compute_lsa_spans


class Fixed:
    num_topics = 300

    def __init__(self, words, dtype):
        self.data = {}
        for k, values in words.items():
            v = np.zeros(300, dtype=dtype)
            v[: len(values)] = values
            self.data[k] = v

    def tokens(self, unused):
        return [["azul"], ["verde"], ["rosa"]]

    def get_vector(self, sentence):
        (k,) = sentence
        return self.data[k]

    def lsa_space(self):
        return self

    def lsa_spans(self, text):
        return compute_lsa_spans(text, self)


def experiment():
    count = 0
    bad = []
    with localcontext() as ctx:
        ctx.prec = 90
        for e, p, h in product((6, 12, 20, 23), (-10, 0, 10), range(4)):
            d = Decimal(2) ** (-e)
            s = Decimal(2) ** p
            x = (2 + d) / (2 * (1 + (1 + d) ** 2)).sqrt()
            y = (Decimal(2) / (2 + h * h)).sqrt()
            expected = (round(float((x + y) / 2), 5), round(float(abs(x - y) / 2), 5))
            for dtype in (np.float32, np.float64):
                pool = Fixed(
                    {"azul": [s, s], "verde": [s, s * (1 + d)], "rosa": [s, -s, h * s]},
                    dtype,
                )
                for metric, ref in zip((LsaSpanMean(), LsaSpanStd()), expected):
                    actual = float(metric.value_for_text(None, rp=pool))
                    if actual != ref:
                        bad.append(
                            [dtype.__name__, e, p, h, metric.column_name, actual, ref]
                        )
                    count += 1
    print(json.dumps({"compared": count, "differences": bad}))
    if bad:
        raise ValueError("different projection")


if __name__ == "__main__":
    experiment()
