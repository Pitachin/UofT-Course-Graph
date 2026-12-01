"""Validate the updated Possible graph, recovery evidence, and paper computations."""
import csv
import hashlib
import json
import unittest

import networkx as nx
import numpy as np

from paper_methods.groups import matrices, maximum_mutual
from paper_methods.metrics import centralities, strata
from paper_methods.tails import fit, simulate_tail
from possible_review import OUTPUT, membership
from sources import HERE


class MembershipTests(unittest.TestCase):
    def test_named_options_survive_unbalanced_grouping(self):
        raw = "PHY131H1 / PHY151H1; (MAT135H1, MAT136H1) / MAT157Y1 )"
        found,_ = membership(raw)
        self.assertEqual(set(found),{"PHY131H1","PHY151H1","MAT135H1","MAT136H1","MAT157Y1"})
        for code,evidence in found.items():
            self.assertEqual(raw[evidence["start"]:evidence["end"]],code)

    def test_exclusion_and_timing_do_not_create_edges(self):
        raw = "MAT135H1 / MAT136H1 (note: MAT136H1 may be taken as a co-requisite) / MAT157Y1"
        self.assertEqual(set(membership(raw)[0]),{"MAT135H1","MAT157Y1"})
        self.assertEqual(set(membership("MAT135H1. Note: MAT136H1 is not accepted preparation.")[0]),{"MAT135H1"})
        self.assertFalse(membership("MAT135H1 is recommended")[0])

    def test_graph_and_remaining_pairs(self):
        stats = json.loads((OUTPUT/"verification_summary.json").read_text())
        for name,digest in stats["input_sha256"].items():
            self.assertEqual(hashlib.sha256((HERE/name).read_bytes()).hexdigest(),digest)
        graph = nx.read_graphml(OUTPUT/"possible.graphml")
        with (OUTPUT/"review_of_2502_pairs.csv").open(newline="") as f:
            decisions = list(csv.DictReader(f))
        self.assertEqual(len(decisions),stats["pairs_reviewed"])
        self.assertEqual(sum(z["decision"]=="accepted" for z in decisions),stats["accepted"])
        self.assertEqual(sum(z["decision"]=="excluded" for z in decisions),stats["excluded"])
        for row in decisions:
            self.assertEqual(graph.has_edge(row["source"],row["target"]),row["decision"]=="accepted")
        for row in json.loads((OUTPUT/"new_edge_evidence.json").read_text()):
            clause = row["clause"]
            self.assertEqual(row["prerequisite"][clause["start"]:clause["end"]],row["source"])


class PaperTests(unittest.TestCase):
    def test_directed_scores_and_sink_strata(self):
        graph = nx.DiGraph([("A","B"),("B","C"),("A","D")])
        scores,_ = centralities(graph)
        self.assertEqual(scores.loc["C","pagerank_paper"],1)
        self.assertGreater(scores.loc["A","pagerank_paper"],scores.loc["B","pagerank_paper"])
        self.assertEqual(scores.loc["B","betweenness"],1)
        layers,_ = strata(graph)
        self.assertEqual(layers.loc["A","stratum"],1)
        self.assertEqual(layers.loc["D","stratum"],3)

    def test_discrete_sampler_and_fit(self):
        sample = simulate_tail(np.random.default_rng(301),10000,3,2.6)
        params = fit(sample)
        self.assertGreaterEqual(params["k_min"],3)
        self.assertAlmostEqual(params["gamma"],2.6,delta=.18)

    def test_area_matrix_and_reciprocal_clique(self):
        graph = nx.DiGraph([("A","C"),("B","C"),("C","A"),("C","D")])
        nx.set_node_attributes(graph,dict(A="AA",B="AA",C="BB",D="CC"),"area")
        _,data = matrices(graph,"area")
        self.assertEqual(data["counts"].at["AA","BB"],2)
        self.assertEqual(data["counts"].at["BB","AA"],1)
        self.assertTrue(np.isinf(data["inverse_surprisal"].at["AA","BB"]))
        self.assertEqual(data["inverse_surprisal"].at["CC","BB"],0)
        group = nx.from_pandas_adjacency(data["binary"],create_using=nx.DiGraph)
        self.assertEqual(maximum_mutual(group),[["AA","BB"]])

    def test_final_analysis_exports(self):
        analysis = OUTPUT/"analysis"
        summary=json.loads((analysis/"summary.json").read_text())
        self.assertEqual(hashlib.sha256((OUTPUT/"possible.graphml").read_bytes()).hexdigest(),summary["graph_input_sha256"])
        graph=nx.read_graphml(analysis/"lcc.graphml")
        self.assertEqual(len(graph),summary["lcc"]["nodes"])
        self.assertEqual(graph.number_of_edges(),summary["lcc"]["edges"])
        self.assertTrue(nx.is_weakly_connected(graph))
        self.assertEqual({tuple(c["members"]) for c in summary["cyclic_components"]},{("HIS394H1","HIS481H1")})
        with (analysis/"power_law_fits.csv").open(newline="") as f:
            fits=list(csv.DictReader(f))
        self.assertEqual(len(fits),3)
        self.assertTrue(all(int(r["reps"])>=1000 and 0<=float(r["p_boot"])<=1 for r in fits))
        with (analysis/"interdependence/area/counts.csv").open(newline="") as f:
            counts=list(csv.reader(f))
        self.assertEqual(sum(sum(map(int,r[1:])) for r in counts[1:]),graph.number_of_edges())

