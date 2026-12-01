"""Edge-multiplicity interdependence and reciprocal cliques (Eqs. 31–34)."""
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

from .metrics import centralities


def matrices(g: nx.DiGraph, attr: str) -> tuple:
    """Use a single assignment per course and preserve the paper's diagonal denominator."""
    labels = pd.Series({n:d[attr] for n,d in g.nodes(data=True)})
    sizes = labels.value_counts().sort_index().rename("courses")
    counts = pd.DataFrame(0,index=sizes.index,columns=sizes.index)
    membership = sizes.index.get_indexer(labels)
    group = dict(zip(labels.index,membership))
    c = np.zeros(counts.shape,dtype=np.int64)
    u,v = zip(*g.edges) if g.number_of_edges() else ([],[])
    np.add.at(c,([group[n] for n in u],[group[n] for n in v]),1)
    counts.iloc[:,:] = c
    prob = counts / np.outer(sizes,sizes)
    with np.errstate(divide="ignore"):
        surprise = np.abs(np.log(prob))
        inverse = 1/surprise
    binary = (inverse>0).astype(int)
    for name in binary:
        binary.at[name,name] = 0
    assert int(counts.sum().sum())==g.number_of_edges() and sizes.sum()==len(g)
    return sizes,dict(counts=counts,probability=prob,surprisal=surprise,inverse_surprisal=inverse,binary=binary)


def maximum_mutual(g: nx.DiGraph) -> list:
    """Enumerate all largest cliques in the reciprocal-only undirected graph."""
    mutual = nx.Graph()
    mutual.add_nodes_from(g)
    mutual.add_edges_from((u,v) for u,v in g.edges if u!=v and g.has_edge(v,u))
    best, size = [],0
    for clique in nx.find_cliques(mutual):
        if len(clique)>size:
            size,best=len(clique),[]
        if len(clique)==size:
            best.append(sorted(clique))
    return sorted(best)


def analyze_groups(g: nx.DiGraph, name: str, out: Path) -> tuple:
    """Write complete group matrices, group-level scores and ordered-pair comparisons."""
    sizes,m = matrices(g,name)
    dest = out/"interdependence"/name
    dest.mkdir(parents=True,exist_ok=True)
    sizes.to_csv(dest/"group_sizes.csv",index_label="group")
    for key,frame in m.items():
        frame.to_csv(dest/f"{key}.csv",index_label="source_to_target")
    weighted = nx.DiGraph()
    weighted.add_nodes_from(sizes.index)
    pairs = []
    for a in sizes.index:
        for b in sizes.index:
            weight = m["inverse_surprisal"].at[a,b]
            if a==b or weight==0:
                continue
            reverse = m["inverse_surprisal"].at[b,a]
            weighted.add_edge(a,b,weight=float(weight),course_edges=int(m["counts"].at[a,b]))
            diff = weight-reverse if np.isfinite(weight) or np.isfinite(reverse) else np.nan
            pairs.append((a,b,weight,reverse,diff,m["counts"].at[a,b]))
    nx.write_graphml(weighted,dest/"network.graphml")
    scores,check = centralities(weighted)  # All centrality functions explicitly ignore weight.
    scores["courses"] = sizes
    scores["intradependence"] = np.diag(m["inverse_surprisal"])
    scores.index.name = "group"
    cols = ["in_degree","out_degree","pagerank_paper","betweenness","intradependence"]
    for col in cols:
        scores["rank_"+col] = scores[col].round(10).rank(ascending=False,method="min").astype(int)
    scores.sort_values("rank_pagerank_paper",kind="stable").to_csv(dest/"rankings.csv")
    pairs = pd.DataFrame(pairs,columns=["source","receiver","inverse_surprisal","reverse","difference","edges"])
    pairs.sort_values(["inverse_surprisal","source","receiver"],ascending=[False,True,True]).to_csv(dest/"cross_group_pairs.csv",index=False)
    leaders = {col:list(scores.index[scores["rank_"+col]==1]) for col in cols}
    cliques = maximum_mutual(weighted)
    return weighted,m["inverse_surprisal"],dict(groups=len(sizes),edges=len(pairs),leaders=leaders,
        maximum_mutual_cliques=cliques,pagerank_check=check,
        strongest=pairs.nlargest(3,"inverse_surprisal").to_dict("records"),
        asymmetric=pairs.nlargest(3,"difference").to_dict("records"))

