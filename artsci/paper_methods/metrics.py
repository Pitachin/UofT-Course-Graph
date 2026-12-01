"""Paper equations for directed graphs, including cyclic observations."""
from collections import Counter
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
from scipy import sparse, stats
from scipy.sparse.linalg import spsolve


def profile(g: nx.DiGraph) -> dict:
    """Summarize weak components, counting isolates among both zero-degree sets."""
    sizes = sorted(map(len,nx.weakly_connected_components(g)),reverse=True)
    isolated = nx.number_of_isolates(g)
    return dict(nodes=len(g),edges=g.number_of_edges(),isolates=isolated,
                isolate_pct=100*isolated/len(g),weak_components=len(sizes),
                component_size_frequency=dict(sorted(Counter(sizes).items())),
                density=nx.density(g),sources=sum(d==0 for _,d in g.in_degree),
                sinks=sum(d==0 for _,d in g.out_degree),dag=nx.is_directed_acyclic_graph(g))


def pearson(x: np.ndarray, y: np.ndarray) -> dict:
    """Return the coefficient and conventional two-sided independent-pair p-value."""
    r,p = stats.pearsonr(x,y)
    return dict(r=float(r),p=float(p),n=len(x))


def pagerank(g: nx.DiGraph) -> tuple:
    """Solve Eq. 18 and independently check normalized reversed-graph PageRank."""
    nodes = list(g)
    a = nx.to_scipy_sparse_array(g,nodelist=nodes,format="csr",weight=None,dtype=float)
    inv = 1 / np.maximum(1,np.asarray(a.sum(axis=0)).ravel())
    system = sparse.eye(len(g),format="csr") - .85*(a @ sparse.diags(inv))
    pi = spsolve(system,np.ones(len(g)))
    residual = float(abs(system@pi-1).max())
    other = nx.pagerank(g.reverse(copy=False),alpha=.85,weight=None,tol=1e-15,max_iter=2000)
    norm = np.array([other[n] for n in nodes])
    err = float(np.max(abs(pi/pi.sum()-norm)))
    # A numerical tie can swap adjacent ranks in either solver.
    inversion = max(0.,float(-np.diff(norm[np.argsort(pi)]).min())) if len(pi)>1 else 0.
    if residual > 1e-9 or err > 1e-10 or inversion>1e-10:
        raise ArithmeticError("PageRank validation failed")
    return pi,norm,dict(max_residual=residual,max_normalized_difference=err,max_rank_inversion=inversion)


def centralities(g: nx.DiGraph) -> tuple:
    """Compute unweighted directed course or binary group centralities exactly."""
    pi,norm,check = pagerank(g)
    bc = nx.betweenness_centrality(g,normalized=False,weight=None,endpoints=False)
    frame = pd.DataFrame(dict(in_degree=dict(g.in_degree),out_degree=dict(g.out_degree))).loc[list(g)]
    frame["total_degree"] = frame.in_degree+frame.out_degree
    frame["pagerank_paper"],frame["pagerank_reversed_normalized"] = pi,norm
    frame["betweenness"] = pd.Series(bc)
    scale = (len(g)-1)*(len(g)-2)
    frame["betweenness_normalized"] = frame.betweenness/scale if scale>0 else 0.
    assert (frame.loc[(frame.in_degree==0)|(frame.out_degree==0),"betweenness"]==0).all()
    return frame,check


DEGREES = ("in_degree","out_degree","total_degree")
METRICS = (*DEGREES,"pagerank_paper","betweenness")


def degrees(frame: pd.DataFrame, edges: int, out: Path) -> dict:
    """Export degree distributions and verify identities (3)–(15)."""
    rows, summary = [], []
    for col in DEGREES:
        vals = frame[col]
        counts = np.bincount(vals)
        for k,n in enumerate(counts):
            rows.append((col,k,n,n/len(vals),counts[k:].sum()/len(vals)))
        summary.append(dict(measure=col,mean=vals.mean(),median=vals.median(),
                            std_population=vals.std(ddof=0),minimum=vals.min(),maximum=vals.max(),
                            **{f"p{p}":vals.quantile(p/100) for p in (10,25,75,90,95,99)}))
    pd.DataFrame(rows,columns=["measure","k","frequency","pmf","ccdf"]).to_csv(out/"degree_distributions.csv",index=False)
    pd.DataFrame(summary).to_csv(out/"degree_statistics.csv",index=False)
    dec = frame.groupby("total_degree").agg(n=("in_degree","size"),mean_in=("in_degree","mean"),
                                            mean_out=("out_degree","mean"))
    np.testing.assert_allclose(dec.mean_in+dec.mean_out,dec.index)
    np.testing.assert_allclose([frame.in_degree.mean(),frame.out_degree.mean(),frame.total_degree.mean()/2],edges/len(frame))
    dec.to_csv(out/"degree_decomposition.csv")
    high = frame.loc[frame.total_degree>=frame.total_degree.quantile(.95)]
    return dict(one_or_two_in_pct=100*frame.in_degree.isin([1,2]).mean(),zero_out_pct=100*(frame.out_degree==0).mean(),
                degree_correlation=pearson(frame.in_degree,frame.out_degree),
                pr_betweenness_correlation=pearson(frame.pagerank_paper,frame.betweenness),
                mean_in=edges/len(frame),high_degree_threshold=int(high.total_degree.min()),
                high_degree_n=len(high),high_degree_out_share=high.out_degree.sum()/high.total_degree.sum())


def ranking(frame: pd.DataFrame, col: str) -> pd.DataFrame:
    """Order tied values by course identifier after rounding numerical solver noise."""
    return frame.sort_index().sort_values(col,ascending=False,kind="stable",key=lambda s:s.round(10))


def rankings(frame: pd.DataFrame, out: Path) -> dict:
    """Export full rankings and typeset-ready Markdown top tables."""
    tops = {}
    positions = pd.DataFrame(index=frame.index)
    for col in METRICS:
        order = ranking(frame,col)[["title",col]].copy()
        order.insert(0,"position",np.arange(1,len(order)+1))
        order.to_csv(out/f"{col}.csv")
        top = order.head(20)
        top.to_csv(out/f"{col}_top20.csv")
        lines = ["| Rank | Course | Title | Score |","|---:|---|---|---:|"]
        for code,row in top.iterrows():
            title = row.title.replace("|","&#124;").replace("\n"," ")
            lines.append(f"| {row.position} | {code} | {title} | {row[col]:.6g} |")
        (out/f"{col}_top20.md").write_text("\n".join(lines)+"\n")
        tops[col] = list(top.index)
        positions[col] = order.position
    positions.sort_values("pagerank_paper").to_csv(out/"rank_comparison.csv")
    return {col:sorted(set(tops["pagerank_paper"])&set(tops[col])) for col in ("out_degree","betweenness")}


def cycles(g: nx.DiGraph) -> list:
    """Return each cyclic SCC, a witness and evidence for every internal edge."""
    records = []
    for members in sorted(sorted(s) for s in nx.strongly_connected_components(g)
                          if len(s)>1 or any(g.has_edge(n,n) for n in s)):
        sub = g.subgraph(members)
        records.append(dict(members=members,witness=nx.find_cycle(sub),
                            edges=[dict(source=u,target=v,**d) for u,v,d in sorted(sub.edges(data=True))]))
    return records


def strata(g: nx.DiGraph) -> tuple:
    """Apply sink stripping to SCC blocks. Singleton blocks recover the DAG method."""
    comps = sorted((sorted(s) for s in nx.strongly_connected_components(g)))
    dag = nx.condensation(g,scc=comps)
    layers = list(reversed(list(nx.topological_generations(dag.reverse(copy=False)))))
    levels = {block:i for i,layer in enumerate(layers,1) for block in layer}
    order = {b:i for i,b in enumerate(nx.lexicographical_topological_sort(dag),1)}
    assert len(levels)==sum(map(len,layers))==len(dag)
    assert all(levels[u]<levels[v] and order[u]<order[v] for u,v in dag.edges)
    # Strict increase at every edge proves strict increase along every nonempty path.
    rows = [(n,b,len(comps[b]),levels[b],order[b]) for n,b in dag.graph["mapping"].items()]
    frame = pd.DataFrame(rows,columns=["code","block","block_size","stratum","block_order"]).set_index("code")
    assert set(frame.index)==set(g) and frame.index.is_unique
    return frame,dag


def hierarchies(g: nx.DiGraph, frame: pd.DataFrame, out: Path, fields=("level","area","division")) -> None:
    """Restrict global strata to each area and screen content-related candidate pairs."""
    import re
    tokens = {n:set(re.findall(r"[a-z]{4,}",g.nodes[n]["title"].lower()))-
              set("with from course topics special advanced studies introduction seminar research selected independent directed study and theory principles methods applications analysis foundations practicum".split())
              for n in g}
    frame.to_csv(out/"topological_strata.csv")
    for field in fields:
        pd.crosstab(frame.stratum,frame[field]).to_csv(out/f"strata_by_{field}.csv")
    candidates = []
    for area,group in frame.groupby("area"):
        group.sort_values(["stratum","code"]).to_csv(out/"reduced_hierarchies"/f"{area}.csv")
        for target,t in group.iterrows():
            nearby = group[(group.stratum==t.stratum-1)&(group.campus==t.campus)&(group.block_size==1)]
            if t.block_size!=1 or not tokens[target]:
                continue
            possible = [(u,sorted(tokens[target]&tokens[u])) for u in nearby.index]
            possible = [(u,terms) for u,terms in possible if terms and not g.has_edge(u,target)]
            if possible:
                ancestors = nx.ancestors(g,target)
                for u,terms in possible:
                    if u not in ancestors:
                        candidates.append((u,target,area,t.stratum-1,t.stratum," | ".join(terms),
                                           g.nodes[u]["title"],g.nodes[target]["title"]))
    pd.DataFrame(candidates,columns=["source","target","area","lower_stratum","upper_stratum",
                 "shared_title_terms","source_title","target_title"]).to_csv(out/"hidden_prerequisite_candidates.csv",index=False)

