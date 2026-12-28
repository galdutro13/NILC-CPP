"""Small independent tests of the pairing, recounts, classification and receipts."""

import json
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path

import numpy as np
import pyarrow as pa

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))

import api_sample
import attribution
import availability
import boundaries
import external_checks
import extra_ud
import issue_scopes
import language
import matrix
import oblique_bounds
import pair_bounds
import panel
import pronouns
import reference
import reference_effects
import reference_overlap
import strata
import trajectory


class Study(unittest.TestCase):
    def test_demonstrative_filter_bounds(self):
        # Exhaustive assignment by position, independent of the grouping
        # by counts used for the full corpus.
        def rates(truth, mask):
            found = sum(
                yes and predicted for yes, predicted in zip(truth, mask, strict=True)
            )
            n, m = sum(mask), sum(truth)
            return (
                Fraction(found, n) if n else None,
                Fraction(found, m) if m else None,
                Fraction(2 * found, n + m) if n + m else None,
            )

        for evidence in product((0, 1), repeat=4):
            known = [i for i, n in enumerate(evidence) if n]
            for kept, removed in product(range(4), repeat=2):
                counts = dict(
                    zip(pair_bounds.FIELDS, (*evidence, kept, removed), strict=True)
                )
                ranges = pair_bounds.bounds(counts)
                mask = [i < 2 for i in known] + [True] * kept + [False] * removed
                actual = [set(), set(), set()]
                for assign in product((True, False), repeat=kept + removed):
                    truth = [i in (0, 2) for i in known] + list(assign)
                    a = rates(truth, [True] * len(truth))
                    b = rates(truth, mask)
                    for seq, x, y in zip(actual, a, b, strict=True):
                        seq.add(None if None in (x, y) else float(y - x))
                for k, seq in zip(("precision", "recall", "f1"), actual, strict=True):
                    self.assertEqual(None in seq, ranges[k]["undefined"] > 0)
                    seq.discard(None)
                    self.assertEqual(min(seq, default=None), ranges[k]["min"])
                    self.assertEqual(max(seq, default=None), ranges[k]["max"])

        self.assertRaises(ValueError, pair_bounds.bounds, dict(counts, tp=-1))

    def test_counts_on_reference_lists(self):
        words = [[], ["É"], ["a", "é", "É"], ["A", "a"]]
        for sentences in product(words, repeat=4):
            all_terms = adjacent = equal = 0
            for j, right in enumerate(sentences):
                for i, left in enumerate(sentences[:j]):
                    for a, b in product(left, right):
                        all_terms += 1
                        if a.lower() == b.lower():
                            equal += 1
                            adjacent += i + 1 == j
            self.assertEqual(
                reference_overlap.count(sentences), [4, equal, adjacent, all_terms]
            )
        self.assertEqual(reference_overlap.count([]), [0, 0, 0, 0])

    def test_syntax_payload_identity(self):
        missing = np.array([[False, True], [False, False]])
        names = ["words", "yngve"]
        scores = np.array([[4.0, np.nan], [2.0, 3.0]])

        def batch(data):
            return api_sample.Outputs(["doc2", "doc1"], names, data, missing)

        expected = batch(scores)
        # A missing statistic, lookup failure and parser failure can all
        # have the same null mask. Only the syntax marker is correct here.
        for i, payload in enumerate(api_sample.SPECIAL):
            data = scores.copy()
            data.view("<u8")[0, 1] = payload
            if i == 1:
                result = api_sample.compare(expected, batch(data))
                self.assertEqual(result["syntax_errors"], 1)
                self.assertEqual(result["failed_documents"], 1)
            else:
                with self.assertRaisesRegex(ValueError, "identity"):
                    api_sample.compare(expected, batch(data))

    def test_paired_expletive_bounds(self):
        known = [(1, 1, 1), (1, 0, 1), (0, 1, 0), (0, 1, 1), (0, 1, 0)]

        def evaluate_all(flags, labels):
            sample = known + [
                (u, v, y) for (u, v), y in zip(flags, labels, strict=True)
            ]
            stats = []
            for j in (0, 1):
                counts = Counter()
                for item in sample:
                    pronouns.point(item[j], item[2], counts)
                stats.append(pronouns.scores(counts))
            return stats

        fixed = evaluate_all([], [])
        # Each possible annotation is shared between the two detectors.
        # Include both directions of disagreement and no unknowns at all.
        for flags in (
            [],
            [(1, 1)],
            [(1, 0), (0, 1)],
            [(0, 0), (1, 0), (1, 1), (1, 1), (0, 1), (0, 1)],
        ):
            outcomes = [
                evaluate_all(flags, y) for y in product((0, 1), repeat=len(flags))
            ]
            for key in ("precision", "recall", "f1"):
                values = [b[key] - a[key] for a, b in outcomes]
                lo, hi = oblique_bounds.interval(*fixed, Counter(flags), key)
                self.assertAlmostEqual(lo, min(values), places=14)
                self.assertAlmostEqual(hi, max(values), places=14)

    def test_issue_scopes(self):
        columns = issue_scopes.scopes()
        self.assertEqual(set(columns), set(range(1, 32)))
        self.assertEqual(
            columns[5],
            {"content_word_" + k for k in ("min", "max", "standard_deviation")},
        )
        self.assertTrue(columns[5] < columns[6])
        self.assertEqual(len(columns[6]), 18)
        self.assertEqual(columns[14], {"cw_freq", "min_cw_freq"})
        self.assertEqual(trajectory.ALLOWED["14"], set())
        self.assertEqual(columns[25], set(panel.FULL))
        self.assertEqual(columns[25], columns[26])
        self.assertEqual(columns[31] - columns[30], {"dep_distance"})

    def test_domain_reference_completeness(self):
        valid = np.ones((6, 2), dtype=bool)
        valid[0, 0] = False
        old = np.zeros_like(valid)
        current = valid.copy()
        current[0, 1] = False
        stats = reference_effects.transitions(valid, old, current, old)
        stats["paired"] = valid
        weights = np.array([10, 1, 1, 1, 1, 1])
        row = reference_effects.group_rates(stats, weights)
        self.assertEqual(row["n_complete"], 5)
        self.assertEqual(row["n_observed"], 6)
        self.assertEqual(row["n_paired"], 11)
        self.assertEqual(row["n_gain"], 10)
        self.assertAlmostEqual(row["p_complete"], 1 / 3)
        self.assertAlmostEqual(row["cell_coverage"], 2 / 3)
        self.assertEqual(row["net"], 0.5)
        self.assertEqual(row["complete_net"], 1)
        valid[1, 0] = False
        stats.update(reference_effects.transitions(valid, old, current, old))
        self.assertNotIn("complete_net", reference_effects.group_rates(stats, weights))
        with self.assertRaisesRegex(ValueError, "insufficient"):
            reference_effects.group_rates(stats, weights[:3])

    def test_raw_agreement_transitions(self):
        # both, gain, loss, neither (same or different), unavailable
        eligible = np.array([[True, True, True], [True, True, False]])
        a = np.array([[True, False, True], [False, False, True]])
        b = np.array([[True, True, False], [False, False, False]])
        same = np.array([[True, False, False], [True, False, True]])
        cells = reference_effects.transitions(eligible, a, b, same)
        self.assertEqual([x.sum() for x in cells.values()], [1] * 5)
        series = {k: x.sum(1) for k, x in cells.items()}
        series["paired"] = eligible.sum(1)
        rates = reference_effects.measures(series, np.array([2.0, 1.0]))
        self.assertEqual(rates, {"ar": 0.5, "br": 0.5, "net": 0})
        reps = reference_effects.measures(series, np.array([[1, 0], [0, 1]]))
        np.testing.assert_array_equal(reps["ar"], [2 / 3, 0])
        self.assertIsNone(reference_effects.measures(series, np.zeros(2)))
        same[0, 1] = True
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            reference_effects.transitions(eligible, a, b, same)

    def test_rare_forms_and_functions(self):
        pron = ["2", "lhe", "_", "PRON", "_", "PronType=Prs", "1", "iobj"]
        verb = ["1", "dará", "_", "VERB", "_", "Tense=Fut", "0", "root"]
        self.assertTrue(external_checks.meso_form("dar-lhe-á", [verb, pron]))
        self.assertFalse(external_checks.meso_form("dar-lhe", [verb, pron]))
        self.assertFalse(external_checks.meso_form("dar-me-á", [verb, pron]))
        past = verb.copy()
        past[5] = "Tense=Past"
        self.assertFalse(external_checks.meso_form("dar-lhe-á", [past, pron]))
        prep = ["3", "de", "_", "ADP", "_", "_", "5", "mark"]
        subj = ["4", "ele", "_", "PRON", "_", "PronType=Prs", "5", "nsubj"]
        inf = ["5", "sair", "_", "VERB", "_", "VerbForm=Inf", "1", "advcl"]
        rows = [
            ("dar-lhe-á", [verb, pron]),
            ("de", [prep]),
            ("ele", [subj]),
            ("sair", [inf]),
        ]
        tagged = [
            [("dar-lhe-á", "V"), ("de", "PREP"), ("ele", "PROPESS"), ("sair", "V")]
        ]
        counts = defaultdict(Counter)
        external_checks.rare({"tokens": rows}, tagged, set(), counts)
        self.assertEqual(counts["automatic"], counts["fixed"])
        for k in ["meso_added_positive", "subject_removed", "inf_removed"]:
            self.assertEqual(counts["automatic"][k], 1)
        sample = {"tokens": rows, "sid": "s", "doc": "d"}
        events = Counter()
        extra_ud.inspect_tokens(sample, tagged, set(), events)
        self.assertEqual(events, Counter(add_positive=1, remove_negative=1))
        scores = {
            m: pronouns.evaluate([sample], {"s": tagged}, set(), m, False)
            for m in extra_ud.MODES
        }
        extra_ud.reconcile_tokens(events, scores)
        scores["inf+meso"]["all"]["tp"] = 0
        with self.assertRaises(ValueError):
            extra_ud.reconcile_tokens(events, scores)
        pron[7] = "expl"
        external_checks.rare({"tokens": rows}, tagged, set(), counts)
        self.assertEqual(counts["fixed"]["meso_added_positive"], 1)
        self.assertEqual(counts["automatic"]["meso_added_unclear"], 1)
        self.assertEqual(counts["fixed"]["subject_head"], 2)

    def test_cintil_clitic_is_not_a_surface_edit(self):
        verb = ["1", "dará", "_", "VERB", "_", "Tense=Fut", "0", "root"]
        pron = ["2", "-lhe", "_", "PRON", "_", "PronType=Prs", "1", "iobj"]
        odd = ["3", "-lhe_", "_", "PRON", "_", "PronType=Prs", "1", "iobj"]
        source = [
            ("dar-lhe-á", [verb, pron]),
            ("-lhe", [pron]),
            ("foo-lhe_", [verb, odd]),
        ]
        rows, converted, unresolved = extra_ud.cintil_rows(source)
        self.assertEqual((converted, unresolved), (1, 1))
        self.assertEqual(rows[0][0], source[0][0])
        self.assertEqual(rows[1:], source[1:])
        self.assertTrue(external_checks.meso_form(*rows[0]))
        self.assertFalse(external_checks.meso_form(*source[0]))
        self.assertEqual(pron[1], "-lhe")

    def test_extra_ud_respects_unknowns(self):
        nan = float("nan")
        ref = pa.array([None, nan, 0.0])
        self.assertTrue(extra_ud.columns_equal(ref, pa.array([None, nan, -0.0])))
        self.assertFalse(extra_ud.columns_equal(ref, pa.array([nan, None, 0.0])))
        self.assertFalse(extra_ud.columns_equal(ref, pa.array([None, nan, 0.00001])))

    def test_passive_infinitive(self):
        tokens = [
            ("de", [["1", "de", "_", "ADP", "_", "_", "4", "mark"]]),
            (
                "elas",
                [["2", "elas", "_", "PRON", "_", "PronType=Prs", "4", "nsubj:pass"]],
            ),
            (
                "serem",
                [["3", "serem", "_", "AUX", "_", "VerbForm=Inf", "4", "aux:pass"]],
            ),
            (
                "vistas",
                [["4", "vistas", "_", "VERB", "_", "VerbForm=Part", "0", "root"]],
            ),
        ]
        auto = [
            [("de", "PREP"), ("elas", "PROPESS"), ("serem", "V"), ("vistas", "PCP")]
        ]
        c = defaultdict(Counter)
        external_checks.rare({"tokens": tokens}, auto, set(), c)
        self.assertEqual(c["automatic"]["subject_auxiliary"], 1)
        self.assertEqual(c["automatic"]["subject_removed"], 1)
        self.assertEqual(c["fixed"]["subject_auxiliary"], 1)
        self.assertEqual(c["fixed"]["subject_removed"], 0)

    def test_external_lemma_pairing(self):
        base = {
            "form": "foi",
            "tag": "V",
            "choices": 2,
            "candidate": True,
            "doc": "a",
            "aligned": True,
            "binary": True,
            "frequency": False,
            "binary_auto": True,
            "frequency_auto": False,
        }
        data = [
            base,
            dict(base, aligned=False, binary=False, frequency=True),
            dict(base, candidate=False, frequency=True, frequency_auto=True),
        ]
        result = external_checks.compare(data)
        manual = result["ambiguous_manual"]
        self.assertEqual((manual["gained"], manual["lost"]), (1, 1))
        self.assertIsNone(manual["net_gain_ci"])
        automatic = result["ambiguous_automatic"]
        self.assertEqual(automatic["n"], 1)
        self.assertEqual(automatic["lost_foi_foram"], 1)
        self.assertEqual(result["eligible_automatic"]["n"], 2)

    def test_nominal_pair_errors(self):
        def instance(sid, pos, dep, nxt, upos):
            tokens = [
                ("a", [["1", "a", "_", "DET", "_", "PronType=Art", "2", "det"]]),
                ("mesma", [["2", "mesma", "_", pos, "_", "_", "3", dep]]),
                (nxt, [["3", nxt, "_", upos, "_", "_", "0", "root"]]),
            ]
            return {"sid": sid, "tokens": tokens}

        rows = [
            instance("subject", "PRON", "nsubj", "casa", "VERB"),
            instance("modifier", "ADJ", "amod", "casa", "NOUN"),
            instance("unknown", "ADJ", "conj", "casa", "NOUN"),
            instance("gap", "ADJ", "amod", "casa", "NOUN"),
        ]
        pred = [[("a", "ART"), ("mesma", "ADJ"), ("casa", "N")]]
        trace = {s["sid"]: pred for s in rows}
        trace["gap"] = [pred[0][:1], pred[0][1:]]
        forms = {"a mesma": "fs"}
        auto = pronouns.uses(rows, trace, forms, False)
        fixed = pronouns.uses(rows, trace, forms, True)
        self.assertEqual(auto["counts"], {"pairs": 4, "uncertain": 1, "unaligned": 1})
        self.assertEqual(auto["literal"]["fp"], 1)
        self.assertEqual(auto["filter"]["tn"], 1)
        self.assertEqual(auto["filter_errors_next_ud_and_used"], {"fn/V/N": 1})
        self.assertEqual(fixed["filter"]["f1"], 1)
        self.assertIsNone(auto["filter"]["precision"])

    def test_reference_bounds(self):
        yes = np.array([[True, True], [True, True], [True, False]])
        observed = np.array([[True, True], [True, False], [True, False]])
        same = np.array([[True, True], [False, False], [True, False]])
        w = np.array([2.0, 1.0, 3.0])
        cells = availability.limits(yes, observed, same, w)
        self.assertEqual(cells["eligible"], 9)
        self.assertEqual(cells["paired"], 8)
        self.assertEqual(cells["equal"], 7)
        self.assertEqual(cells["lower"], 7 / 9)
        self.assertEqual(cells["upper"], 8 / 9)
        self.assertRaises(ValueError, availability.limits, yes, same, observed, w)
        docs = availability.documents(yes, observed, same, w)
        self.assertEqual(docs["complete_match"], 1)
        self.assertEqual(docs["known_difference"], 1)
        self.assertEqual(docs["undecided"], 1)
        self.assertEqual(docs["difference_lower"], 1 / 6)
        self.assertEqual(docs["difference_upper"], 4 / 6)

    def setUp(self):
        wd = tempfile.TemporaryDirectory()
        self.addCleanup(wd.cleanup)
        self.directory = Path(wd.name)

    def test_pairing(self):
        # Identical ids with changed content or a different physical mask
        # must not count as agreement.
        self.assertFalse(panel.same(None, np.nan))
        self.assertTrue(panel.same(np.nan, np.nan))
        self.assertFalse(panel.same(0.0, None))
        self.assertFalse(panel.same(1.0, np.nextafter(1.0, 2.0)))
        self.assertFalse(panel.same(float("inf"), float("-inf")))
        self.assertIsNone(matrix.contrast(None, 0))
        self.assertEqual(matrix.contrast(5.0, 3.0), -2.0)
        self.assertEqual(matrix.state(np.nan), "nan")
        self.assertEqual(matrix.state(0.0), "zero")
        self.assertEqual(matrix.state("RuntimeError"), "error_RuntimeError")
        self.assertEqual(matrix.classify(0, 1, 1, "14", "cw_freq", 3), "policy_14")
        self.assertEqual(matrix.classify(0, 1, 2, "14", "cw_freq", 3), "unexplained")
        self.assertEqual(
            matrix.classify(0, 1, 0, "14", "cw_freq", 3), "unexplained_control"
        )
        self.assertEqual(
            matrix.classify(None, None, 0, None, "verbs_min", 0), "policy_5+6"
        )
        self.assertEqual(
            matrix.classify(None, None, 0, None, "verbs_min", 7),
            "unavailable_candidate",
        )
        self.assertEqual(
            matrix.classify(None, None, "RuntimeError", None, "yngve", 7),
            "unavailable_reference",
        )
        v = matrix.row(
            "x", "yngve", 0, None, None, "RuntimeError", None, "lx_limit", None, 7, 1
        )
        self.assertEqual(v["a_state"], "partial_zero")
        self.assertEqual(v["b_state"], "lx_limit")
        self.assertTrue(v["changed"])
        self.assertIsNone(v["delta_ab"])

    def test_syntax(self):
        log = self.directory / "diag"
        record = {
            "document_id": "d",
            "lx_omitted": 1,
            "dep_distance": 3.0,
            **dict.fromkeys(panel.LX),
        }
        msg = "syntax error row 1 lx_limit=1 lx_incomplete=0 dep_incomplete=0\n"
        log.write_text(msg)
        self.assertEqual(len(panel.syntax([record], log)["d"]), 6)
        for altered in (
            "",
            msg + msg,
            msg.replace("row 1", "row 2"),
            msg.replace("limit=1", "limit=0"),
        ):
            log.write_text(altered)
            self.assertRaises(ValueError, panel.syntax, [record], log)
        log.write_text(msg)
        self.assertRaises(ValueError, panel.syntax, [{**record, "yngve": 0}], log)

    def test_stream(self):
        dst = self.directory / "events"
        rows = [
            ["d", "start", 0],
            ["d", "begin", 1, "yngve"],
            ["d", "value", 2, "yngve", "RuntimeError"],
            ["d", "begin", 3, "frazier"],
        ]

        def write(rows):
            dst.write_text("".join(json.dumps(r) + "\n" for r in rows) + '["d","value"')

        names = {"yngve", "frazier"}
        write(rows)
        r = reference.events(dst, names, {"d"})["d"]
        self.assertEqual(r["values"], {"yngve": "RuntimeError"})
        self.assertEqual(r["wait"], "frazier")
        ledger = reference.Ledger([{"uid": "d", "text_sha": "abc"}])
        ledger.add("d", "first", r, names, 124)
        self.assertEqual(next(ledger.records())["pending"]["frazier"], "timeout")
        retry = {"values": {"yngve": 1, "frazier": 0}}
        ledger.add("d", "second", retry, names, 0)
        ledger.add("d", "third", r, names, 124)
        self.assertEqual(next(ledger.records())["values"], retry["values"])
        self.assertRaises(ValueError, ledger.add, "d", "second", retry, names, 0)
        self.assertRaises(
            ValueError,
            ledger.add,
            "d",
            "fourth",
            {"values": {"yngve": 0}},
            {"yngve"},
            0,
        )
        for extra in (
            ["d", "end", 4],
            ["d", "value", 4, "yngve", 0],
            ["d", "value", 2, "frazier", 1],
        ):
            write(rows + [extra])
            self.assertRaises(ValueError, reference.events, dst, names, {"d"})

    def test_independent_counts(self):
        self.assertEqual(boundaries.cleanup("A[...]( )B•C"), "A( )B C")
        self.assertEqual(boundaries.cleanup("A[...][...]B"), "A B")
        self.assertEqual(
            boundaries.cleanup("e\u0301•4 aqui <i>já</i>"), "e\u0301 4 aqui <i>já</i>"
        )
        control = boundaries.recount("1,2?! - - x—", 9)
        self.assertEqual(control["digit1_dash1"]["marks"], 5)
        self.assertEqual(control["digit1_dash1"]["punctuation_diversity"], 0.8)
        self.assertEqual(control["digit0_dash1"]["marks"], 6)
        self.assertEqual(boundaries.moving_ttr(["x"] * 100 + ["y"]), 0.015)
        tags = [[("Gato", "N"), ("dorme", "V"), (".", "PU")], [("?", "PU")]]
        r = language.proportions(tags)
        self.assertEqual(r["no_words"], 1)
        self.assertEqual(r["old"]["verbs_max"], 0)
        self.assertEqual(r["current"]["verbs_max"], 0.5)
        self.assertEqual(r["current"]["content_word_min"], 1.0)
        self.assertEqual(r["eligibility"]["content_word_min"], 0.66667)
        self.assertEqual(r["divisor"]["content_word_min"], 0)
        self.assertEqual(set(r["current"]), panel.MORPH)
        self.assertTrue(
            all(x is None for x in language.proportions(tags[1:])["current"].values())
        )
        measured = language.recount(tags, (set(), {}, {}), (set(), {}, {}))
        self.assertEqual(measured["old"], r["old"])
        self.assertIn("original_demonstratives", measured)

    def test_resources(self):
        self.assertEqual(trajectory.expected_resources("27"), panel.inventory("A"))
        self.assertEqual(trajectory.expected_resources("B"), panel.inventory("B"))
        self.assertEqual(
            {s["issue"] for s in trajectory.STAGES}, set(trajectory.ALLOWED)
        )
        self.assertEqual(
            trajectory.expected_resources("13")["patterns.json"], trajectory.PATTERNS_9
        )
        self.assertNotEqual(
            trajectory.PATTERNS_9, panel.inventory("B")["patterns.json"]
        )
        self.assertEqual(len(panel.FULL), len(set(panel.FULL)))
        self.assertEqual(
            sorted(panel.FULL), sorted(k for t in panel.FAMILIES.values() for k in t)
        )

    def test_attribution(self):
        k = ("d", "x")
        cells = {k: {"a": 1, "b": 1, "changed": False}}
        r = {"document_id": "d", "metric": "x"}
        events = [
            dict(r, issue="25", before=1, after=2),
            dict(r, issue="26", before=2, after=1),
        ]
        proof = dict(
            r, first="25", second="26", initial=1, only_first=2, only_second=1, both=1
        )
        chain = attribution.paths(events, cells)
        marginal = attribution.marginal([proof], chain)
        self.assertEqual(marginal["25"], [(k, True, False, False)])
        self.assertEqual(marginal["26"], [(k, True, False, False)])
        meta = [
            {
                "uid": "d",
                "weight": 1,
                "n": 1,
                "N": 1,
                "genre": "g",
                "source": "s",
                "band": 1,
            }
        ]
        issues, metrics, order = attribution.aggregate(meta, cells, chain, marginal)
        self.assertEqual(len(issues), 31)
        self.assertEqual(sum(x["cancelled"] for x in issues), 2)
        self.assertEqual(
            attribution.sequences(meta, cells, chain),
            [
                {
                    "metric": "x",
                    "sequence": "25>26",
                    "changed": False,
                    "cells": 1,
                    "proportion": 1.0,
                }
            ],
        )
        self.assertEqual(sum(x["conditional_delta"] for x in metrics), 0)
        self.assertEqual(sum(x["events"] for x in order), 2)
        for bad in (events[:1], events[::-1], events + events):
            self.assertRaises(ValueError, attribution.paths, bad, cells)
        for bad in ([], [proof, proof], [dict(proof, both=0)]):
            self.assertRaises(ValueError, attribution.marginal, bad, chain)

    def test_issue_domains(self):
        rows, cells, events = [], {}, []
        for source, count, N, hits in [("a", 40, 80, 10), ("b", 40, 240, 30)]:
            for i in range(count):
                uid = source + str(i)
                rows.append(
                    {
                        "uid": uid,
                        "genre": "g",
                        "source": source,
                        "band": 1,
                        "n": count,
                        "N": N,
                        "weight": N / count,
                    }
                )
                if i < hits:
                    for metric in ("x", "y", "z"):
                        end = {"x": 1, "y": 0, "z": 2}[metric]
                        cells[uid, metric] = {"a": 0, "b": end, "changed": end != 0}
                        r = {"document_id": uid, "metric": metric}
                        events.append(dict(r, issue="25", before=0, after=1))
                        if end != 1:
                            events.append(dict(r, issue="26", before=1, after=end))
        chain = attribution.paths(events, cells)
        groups, diffs = attribution.by_domain(rows, cells, chain)
        (g,) = [r for r in groups if r["level"] == "genre" and r["issue"] == "25"]
        self.assertEqual(g["documents"], 40)
        self.assertEqual(g["p_mean"], 0.625)
        self.assertEqual(g["events"], 120)
        self.assertEqual(g["mean_events"], 1.875)
        for k in ("exclusive_final", "shared_final", "cancelled"):
            self.assertEqual(g[k], 40)
        self.assertEqual(len(diffs), len(attribution.ISSUES))
        (d,) = [r for r in diffs if r["issue"] == "25"]
        self.assertAlmostEqual(d["difference"], 0.5, places=14)
        margin = 1.95996398454 * ((1 / 2 + 5 / 6) * 0.25 * 0.75 / 39) ** 0.5
        self.assertAlmostEqual(d["lo"], 0.5 - margin)
        self.assertAlmostEqual(d["hi"], 0.5 + margin)
        self.assertTrue(
            all(r["lo"] is None for r in diffs if r["issue"] not in {"25", "26"})
        )

    def test_common_support(self):
        rows = []
        for source, n, N in [("a", 8, 24), ("b", 5, 100), ("unsupported", 2, 30)]:
            for band, genre in ((1, "g"), (2, "g"), (2, "?")):
                rows.extend(
                    [
                        {"source": source, "N": N, "genre": genre, "band": band}
                        for _ in range(n)
                    ]
                )
        comparisons = list(strata.contrasts(rows))
        self.assertEqual(len(comparisons), 2)
        for h, x, y in comparisons:
            self.assertTrue(
                all(
                    x[i] == y[i] == 0
                    for i, r in enumerate(rows)
                    if r["source"] == "unsupported" or r["genre"] == "?"
                )
            )
            self.assertNotIn("unsupported", h["support"])
            self.assertAlmostEqual(x.sum(), 1.0)
            self.assertAlmostEqual(y.sum(), 1.0)


if __name__ == "__main__":
    unittest.main()
