"""Check path semantics and both network exports."""
import csv
import unittest

import networkx as nx

from network_logic import by_cohort, classify_paths, parse
from networks import DEST
from sources import read_json


class PathTests(unittest.TestCase):
    def test_mandatory_is_the_intersection_of_legal_paths(self):
        roles,must = classify_paths(parse("(MAT135H1, MAT136H1)/(MAT135H1, MAT138H1)"))
        self.assertEqual(must,{"MAT135H1"})
        self.assertEqual(set(roles),{"MAT135H1","MAT136H1","MAT138H1"})

    def test_permission_and_outside_option(self):
        self.assertEqual(classify_paths(parse("MAT135H1 and permission of the instructor"))[1],{"MAT135H1"})
        self.assertEqual(classify_paths(parse("MAT135H1 or permission of the instructor"))[1],set())
        self.assertEqual(classify_paths(parse("MAT135H1 / MAT135H5"))[1],set())

    def test_pool_and_cohort_requirements(self):
        self.assertEqual(classify_paths(parse("1.0 credit from MAT135H1, MAT136H1, MAT148H1"))[1],set())
        self.assertEqual(classify_paths(parse("1.0 credit from MAT135H1, MAT136H1"))[1],{"MAT135H1","MAT136H1"})
        self.assertEqual(classify_paths(parse("MAT135H1, and one of MAT136H1 or MAT138H1"))[1],{"MAT135H1"})
        parsed = by_cohort("MAT135H1; MAT136H1 Prerequisite for Engineering students: MAT135H1; MAT138H1")
        self.assertEqual(classify_paths(parsed)[1],{"MAT135H1"})

    def test_ambiguity_and_grades(self):
        self.assertEqual(classify_paths(parse("MAT135H1, MAT136H1 or permission of instructor"))[1],set())
        self.assertIsNone(parse("85% in MAT247H1 / MAT247H5"))
        node = parse("MAT135H1 with a minimum grade of 63%")
        self.assertEqual(node["minimum_grade"],{"percent":63})
        self.assertIsNone(parse("MAT135H1 is recommended"))


class ExportTests(unittest.TestCase):
    def test_partitions_and_graph_artifacts(self):
        summary = read_json(DEST/"summary.json")
        with (DEST/"all_internal_pairs.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),sum(summary["legacy_counts"].values()))
        self.assertEqual(len(rows),len({(r["source"],r["target"]) for r in rows}))
        self.assertEqual(len(rows),sum(summary["all_pairs_by_category"].values()))
        graphs = {}
        for kind,stats in summary["graph_stats"].items():
            g = nx.read_graphml(DEST/(kind+".graphml"))
            graphs[kind] = g
            want = {(r["source"],r["target"]) for r in rows if r[kind]=="True"}
            self.assertEqual(set(g.edges),want)
            self.assertEqual(g.number_of_edges(),stats["edges"])
            self.assertEqual(len(g),stats["nodes"])
            self.assertEqual(nx.number_of_isolates(g),stats["isolates"])
            self.assertEqual(nx.number_weakly_connected_components(g),stats["weak_components"])
            with (DEST/(kind+"_lcc.csv")).open(newline="") as f:
                largest = {r["code"] for r in csv.DictReader(f)}
            self.assertEqual(len(largest),max(map(len,nx.weakly_connected_components(g))))
            self.assertEqual(g.subgraph(largest).number_of_edges(),stats["lcc_edges"])
            self.assertEqual(nx.is_directed_acyclic_graph(g),stats["is_dag"])
            self.assertEqual(nx.number_of_selfloops(g),stats["self_loops"])
        self.assertEqual(set(graphs["mandatory"]),set(graphs["possible"]))
        self.assertLessEqual(set(graphs["mandatory"].edges),set(graphs["possible"].edges))
        for u,v in (("HIS394H1","HIS481H1"),("HIS481H1","HIS394H1")):
            self.assertTrue(graphs["possible"].has_edge(u,v))
            self.assertFalse(graphs["mandatory"].has_edge(u,v))
        self.assertFalse(graphs["possible"].has_edge("STA302H1","ECO475H1"))

