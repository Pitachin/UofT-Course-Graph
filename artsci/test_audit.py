"""Regression and integrity checks for the Arts & Science audit."""
import csv
import gzip
import hashlib
import unittest
from collections import Counter

import networkx as nx

from audit import OUT, ROOT
from logic import formula, inline_non_prerequisites, explicit_credit_pool
from sources import EVIDENCE, MANIFEST, read_json


class LogicTests(unittest.TestCase):
    def test_grouping_and_grade(self):
        parsed = formula("  [MAT148H1, MAT149H1]/MAT137Y1 (73%), MAT223H1")
        self.assertEqual(parsed["type"],"all")
        options = parsed["children"][0]
        self.assertEqual(options["type"],"any")
        self.assertEqual(options["children"][0]["type"],"all")
        self.assertEqual(options["children"][1]["minimum_grade"]["percent"],73)
        self.assertEqual(parsed["children"][1]["code"],"MAT223H1")
        self.assertIsNone(formula("(MAT148H1 / MAT149H1]"))

    def test_non_prerequisite_context(self):
        raw = "STA220H1 / ECO220Y1 (note: ECO220Y1 may be taken as a co-requisite)"
        roles = inline_non_prerequisites(raw)
        self.assertEqual(len(roles),2)
        self.assertEqual(set(roles.values()),{"concurrent_or_prior"})
        self.assertIsNone(formula("STA220H1 or permission"))

    def test_credit_pool_span(self):
        raw = "14.0 credits and 1.0 credit from the following: HIS319H1 , HIS322H1 1"
        pool = explicit_credit_pool(raw)["children"][1]
        self.assertEqual(pool["credits"],"1.0")
        for course in pool["pool"]["children"]:
            start,end = course["code_span"]
            self.assertEqual(raw[start:end],course["code"])


class OutputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = read_json(OUT/"summary.json")
        cls.courses = {row["code"]:row for row in read_json(OUT/"courses.json")}
        cls.records = read_json(OUT/"reference_occurrences.json")

    def test_inputs_and_gzip_html(self):
        for path,digest in read_json(OUT/"input_sha256.json").items():
            self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),digest)
        for row in read_json(MANIFEST).values():
            body = gzip.decompress((EVIDENCE/row["file"]).read_bytes())
            self.assertEqual(hashlib.sha256(body).hexdigest(),row["sha256"])

    def test_inventory_and_spot_checks(self):
        inv = read_json(OUT/"catalogue_inventory.json")
        self.assertEqual(set(p["page"] for p in inv["pages"]),set(range(self.summary["search_pages"])))
        self.assertEqual(len(self.courses),self.summary["current_unique_courses"])
        self.assertEqual(Counter(r["subject_code"] for r in self.courses.values()),self.summary["course_counts_by_subject"])
        for check in read_json(OUT/"detail_checks.json"):
            self.assertEqual(check["status"],200)
            self.assertFalse({"heading","prereq","corequisite","exclusion"}.intersection(check["differences"]))

    def test_every_edge_has_a_literal_validated_prerequisite(self):
        with (OUT/"internal_edges.csv").open(newline="") as f:
            exported = {(r["source"],r["target"]) for r in csv.DictReader(f)}
        included = set()
        for r in self.records:
            course = self.courses[r["target"]]
            self.assertEqual(course[r["field"]][r["start"]:r["end"]],r["literal"])
            if r["included"]:
                self.assertEqual(r["field"],"prereq")
                self.assertEqual(r["scope"],"inside_artsci")
                self.assertTrue(r["relation_confirmed"])
                self.assertEqual(r["source"],r["literal"].upper())
                self.assertIn(r["source"],self.courses)
                included.add((r["source"],r["target"]))
        self.assertEqual(included,exported)
        self.assertEqual(len(included),self.summary["internal_directed_edges"])
        graph = nx.DiGraph()
        graph.add_nodes_from(self.courses)
        graph.add_edges_from(exported)
        self.assertEqual(nx.number_of_isolates(graph),self.summary["isolated_nodes"])
        self.assertEqual(nx.is_directed_acyclic_graph(graph),self.summary["projection_is_dag"])
        for group in read_json(OUT/"cycles.json"):
            self.assertTrue(all(graph.has_edge(u,v) for u,v in group["cycle"]))

