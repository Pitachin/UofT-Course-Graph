"""Reproduce Caltech Sections II–V on the verified A&S Possible network."""
import argparse
import csv
import hashlib
import importlib.metadata
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
from scipy.stats import binomtest

from paper_methods import figures
from paper_methods.groups import analyze_groups
from paper_methods.metrics import DEGREES, METRICS, centralities, degrees, profile, ranking, rankings, strata, hierarchies
from paper_methods.tails import bootstrap
from possible_review import OUTPUT
from sources import read_json, write_json

REFERENCE = "11d437e"


def json_values(value):
    """Convert numerical scalars and represent infinities explicitly in JSON."""
    if isinstance(value, dict):
        return {k:json_values(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):
        return [json_values(v) for v in value]
    if isinstance(value,np.generic):
        return json_values(value.item())
    if isinstance(value,float) and not np.isfinite(value):
        return "Infinity" if value>0 else "-Infinity" if value<0 else None
    return value


def write_hierarchies(graph, attributes, out):
    """Export sink strata and reduced hierarchies with a separate candidate screen."""
    layers,dag = strata(graph)
    frame = layers.join(attributes)
    hierarchies(graph,frame,out,fields=("level","area"))
    # An unresolved explicit mention remains a mention. Do not call it hidden.
    candidates = pd.read_csv(out/"hidden_prerequisite_candidates.csv")
    from networks import DEST
    observed = pd.read_csv(DEST/"all_internal_pairs.csv",usecols=["source","target"])
    screened = candidates.merge(observed.assign(observed=True),how="left",on=["source","target"])
    final = screened[screened["observed"].isna()].drop(columns="observed")
    final.to_csv(out/"hidden_prerequisite_candidates.csv",index=False)
    counts = nx.DiGraph()
    for block in sorted(dag):
        members = sorted(dag.nodes[block]["members"])
        counts.add_node(block,courses=" | ".join(members),stratum=int(layers.at[members[0],"stratum"]))
    counts.add_edges_from(sorted(dag.edges))
    nx.write_graphml(counts,out/"scc_condensation.graphml")
    return layers,frame,len(dag),len(final)


def export_graphs(full,lcc,scores,layers,out):
    """Export enriched graphs with full degrees and LCC-only model statistics."""
    for n in full:
        full.nodes[n].update(full_in_degree=full.in_degree(n),full_out_degree=full.out_degree(n))
    metrics=scores[[*METRICS,"pagerank_reversed_normalized","betweenness_normalized"]].join(layers)
    for n,row in metrics.to_dict("index").items():
        full.nodes[n].update(row)
    nx.write_graphml(full,out/"full.graphml")
    nx.write_graphml(full.subgraph(lcc),out/"lcc.graphml")


def calculate(out: Path, reps: int, seed: int):
    """Run all requested analyses without opening the Mandatory graph."""
    source = OUTPUT/"possible.graphml"
    full = nx.read_graphml(source)
    verification = read_json(OUTPUT/"verification_summary.json")
    lcc = full.subgraph(max(nx.weakly_connected_components(full),key=len)).copy()
    for folder in (out,out/"figures",out/"rankings",out/"reduced_hierarchies"):
        folder.mkdir(parents=True,exist_ok=True)
    for graph in (full,lcc):
        for code,data in graph.nodes(data=True):
            data.update(area=data["subject_code"], campus="A&S catalogue",level=str(int(code[3])*100))
    expected = verification["structure"]
    assert (len(full),full.number_of_edges(),nx.number_of_isolates(full))==tuple(expected[k] for k in ("nodes","edges","isolates"))
    assert (len(lcc),lcc.number_of_edges())==tuple(expected[k] for k in ("lcc_nodes","lcc_edges"))
    assert not any(u==v for u,v in full.edges)
    # Sections III–V refer to G, the largest weakly connected component.
    attrs = pd.DataFrame.from_dict(dict(lcc.nodes(data=True)),orient="index")
    attrs.index.name="code"
    scores,pr_check = centralities(lcc)
    scores=scores.join(attrs[["title","area","level"]])
    scores.index.name="code"
    scores.to_csv(out/"course_centralities.csv")
    local_degrees = degrees(scores,lcc.number_of_edges(),out)
    overlap = rankings(scores,out/"rankings")
    fits = []
    for i,col in enumerate(DEGREES):
        result=bootstrap(scores[col].to_numpy(),reps,seed+i,out/".tail_cache")
        ci = binomtest(result["exceedances"],reps).proportion_ci()
        fits.append(dict(measure=col,**result,mc_ci95_low=ci.low,mc_ci95_high=ci.high,
                         decision="reject" if result["p_boot"]<.1 else "fail_to_reject"))
    table = pd.DataFrame(fits).set_index("measure")
    table.to_csv(out/"power_law_fits.csv")
    strata_rows,levels,blocks,candidates = write_hierarchies(lcc,attrs,out)
    export_graphs(full,lcc,scores,strata_rows,out)
    weighted,matrix,areas=analyze_groups(lcc,"area",out)
    areas["maximum_clique_size"]=max(map(len,areas["maximum_mutual_cliques"]),default=0)
    write_json(out/"maximum_mutual_cliques.json",areas["maximum_mutual_cliques"])
    pd.DataFrame({"stratum":levels.stratum.value_counts().sort_index().index,
                  "courses":levels.stratum.value_counts().sort_index().values}).to_csv(out/"strata_sizes.csv",index=False)
    pd.DataFrame({
        "full":pd.Series([d["area"] for _,d in full.nodes(data=True)]).value_counts(),
        "lcc":attrs.area.value_counts()
    }).fillna(0).astype(int).sort_index().to_csv(out/"subject_coverage.csv",index_label="subject_code")
    summary = dict(
        graph_input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        reference_implementation=REFERENCE,packages={
            p:importlib.metadata.version(p) for p in ("networkx","numpy","pandas","scipy","matplotlib","igraph")
        },repetitions=reps,seed=seed,full=profile(full),lcc=profile(lcc),
        verification={k:verification[k] for k in ("pairs_reviewed","accepted","remaining")},
        degree=local_degrees,pagerank_validation=pr_check,
        rankings_top20_overlap=overlap,power_law=fits,top_courses={
            metric:{"code":str(rank.index[0]),"score":rank[metric].iloc[0]}
            for metric in METRICS for rank in (ranking(scores,metric),)
        },strata=int(strata_rows.stratum.max()),scc_blocks=blocks,
        cyclic_components=read_json(OUTPUT/"possible_cycles.json"),hidden_candidates=candidates,area=areas
    )
    write_json(out/"summary.json",json_values(summary))
    print("Possible network metrics and validation saved",flush=True)
    figures.distributions(scores,table,out/"figures")
    figures.hierarchy(levels,out/"figures")
    figures.group_plots(weighted,matrix,"area",out/"figures")
    figures.networks(full,lcc,scores,out/"figures",seed)
    print("Publication figures exported",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap",type=int,default=1000)
    parser.add_argument("--seed",type=int,default=221001)
    parser.add_argument("--output",type=Path,default=OUTPUT/"analysis")
    options=parser.parse_args()
    if options.bootstrap<1:
        parser.error("--bootstrap must be positive")
    calculate(options.output,options.bootstrap,options.seed)

