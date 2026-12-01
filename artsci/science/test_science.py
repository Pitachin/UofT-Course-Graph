"""Check the exact induced graph, scope evidence, and audited statistics."""
import csv
import hashlib
import unittest

import networkx as nx
import numpy as np
import pandas as pd

# Import the existing launcher to initialize sibling module resolution.
from run import ROOT
from possible_review import OUTPUT
from sources import MANIFEST, read_json


def rows(name):
    """Read one Science CSV export."""
    with (ROOT/name).open(newline="",encoding="utf-8") as f:
        return list(csv.DictReader(f))


class ScienceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full=nx.read_graphml(ROOT/"full.graphml")
        cls.lcc=nx.read_graphml(ROOT/"lcc.graphml")
        cls.parent=nx.read_graphml(OUTPUT/"possible.graphml")
        cls.summary=read_json(ROOT/"summary.json")
        cls.scope=read_json(ROOT/"scope_summary.json")

    def test_scope_lists_and_evidence(self):
        selected={r["code"] for r in rows("included_courses.csv")}
        excluded={r["code"] for r in rows("excluded_courses.csv")}
        self.assertFalse(selected & excluded)
        self.assertEqual(selected|excluded,set(self.parent))
        self.assertEqual(selected,set(self.full))
        manifest=read_json(MANIFEST)
        for r in rows("scope_decisions.csv"):
            self.assertEqual(r["evidence_sha256"],manifest[r["catalogue_page"]]["sha256"])
            self.assertTrue(r["reason"])
            if r["included"]=="True":
                self.assertTrue(r["catalogue_description"] and r["domain"])
        for code in ("PSY290H1","COG260H1","GGR203H1","JEG206H1","ENV316H1","MAT158H1"):
            self.assertIn(code,selected)
        for code in ("PSY395H1","COG345H1","GGR332H1","ENV422H1","MAT390H1"):
            self.assertIn(code,excluded)

    def test_induced_edges_and_failure_boundary(self):
        expected=set(self.parent.subgraph(self.full).edges)
        self.assertEqual(expected,set(self.full.edges))
        actual={(r["source"],r["target"]) for r in rows("boundary_edges.csv")}
        boundary={(u,v) for u,v in self.parent.edges if (u in self.full)!=(v in self.full)}
        self.assertEqual(actual,boundary)
        self.assertEqual(len(actual),self.scope["boundary_edges"])
        self.assertTrue(all(d["evidence_clause"] for _,_,d in self.full.edges(data=True)))
        for path,sha in self.scope["sources_sha256"].items():
            self.assertEqual(hashlib.sha256((ROOT.parent/path).read_bytes()).hexdigest(),sha)
        parent_summary=read_json(OUTPUT/"analysis/summary.json")
        self.assertEqual(hashlib.sha256((OUTPUT/"possible.graphml").read_bytes()).hexdigest(),
                         parent_summary["graph_input_sha256"])

    def test_independent_lcc_and_course_scores(self):
        component=max(nx.weakly_connected_components(self.full),key=len)
        self.assertEqual(component,set(self.lcc))
        self.assertEqual(set(self.full.subgraph(component).edges),set(self.lcc.edges))
        self.assertEqual(nx.number_of_isolates(self.full),self.summary["full"]["isolates"])
        scores=pd.read_csv(ROOT/"course_centralities.csv").set_index("code")
        self.assertEqual(set(scores.index),component)
        self.assertTrue(np.isclose(scores.pagerank_reversed_normalized.sum(),1.0))
        self.assertTrue(np.isclose(scores.in_degree.mean(),self.lcc.number_of_edges()/len(self.lcc)))
        np.testing.assert_allclose(scores.pagerank_paper/scores.pagerank_paper.sum(),
                                   scores.pagerank_reversed_normalized,atol=1e-10)
        parent_scores=pd.read_csv(OUTPUT/"analysis/course_centralities.csv").set_index("code")
        self.assertGreater(abs(scores.at["ECO220Y1","betweenness"]-parent_scores.at["ECO220Y1","betweenness"]),1)

    def test_dag_strata_bootstrap_and_counts(self):
        hierarchy=pd.read_csv(ROOT/"topological_strata.csv").set_index("code")
        self.assertTrue(nx.is_directed_acyclic_graph(self.full))
        self.assertFalse(read_json(ROOT/"cycles.json"))
        self.assertTrue(all(hierarchy.at[u,"stratum"]<hierarchy.at[v,"stratum"] for u,v in self.lcc.edges))
        self.assertTrue(all(int(r["reps"])>=1000 for r in rows("power_law_fits.csv")))
        matrix=pd.read_csv(ROOT/"interdependence/area/counts.csv",index_col=0)
        self.assertEqual(int(matrix.to_numpy().sum()),self.lcc.number_of_edges())
        for clique in read_json(ROOT/"maximum_mutual_cliques.json"):
            self.assertTrue(all(matrix.at[a,b]>0 for a in clique for b in clique if a!=b))

