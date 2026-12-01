"""Rebuild and independently analyze the Science-induced Possible graph."""
import argparse
import hashlib
import sys
from pathlib import Path
from unittest.mock import patch

# The existing A&S research modules are ordinary sibling modules, not a package.
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import networkx as nx
import numpy as np
import pandas as pd
from scipy.stats import binomtest

from analyze_possible import export_graphs, json_values, write_hierarchies
from paper_methods import figures
from paper_methods.groups import analyze_groups
from paper_methods.metrics import DEGREES, METRICS, centralities, degrees, profile, ranking, rankings
from paper_methods.tails import bootstrap
from sources import read_json, write_json

from build import ROOT, build
from questions import answer


def cycle_evidence(g):
    """Retain all cyclic edges under this particular Science node selection."""
    reviews=[]
    for members in sorted(sorted(c) for c in nx.strongly_connected_components(g)
                          if len(c)>1 or any(g.has_edge(n,n) for n in c)):
        sub=g.subgraph(members)
        reviews.append(dict(courses=members,cycle=nx.find_cycle(sub,source=members[0]),
                            edges=[dict(source=a,target=b,**d) for a,b,d in sorted(sub.edges(data=True))]))
    return reviews


def plots(g,lcc,scores,fits,layers,subject_graph,subject_matrix,out,seed):
    """Render the shared paper figures with Science labels and a domain heatmap."""
    import matplotlib.pyplot as plt
    from matplotlib.text import Text

    folder=out/"figures"
    exporter=figures.save

    def save_science(fig, directory, name, dpi=240):
        for label in fig.findobj(Text):
            value=label.get_text()
            for brand in ("University of Toronto Arts & Science","UofT Arts & Science"):
                if brand in value:
                    label.set_text(value.replace(brand,"UofT Arts & Science · Science courses"))
                    break
        exporter(fig,directory,name,dpi)

    with patch.object(figures,"save",save_science):
        figures.distributions(scores,fits,folder)
        figures.hierarchy(layers,folder)
        figures.group_plots(subject_graph,subject_matrix,"area",folder)
        figures.networks(g,lcc,scores,folder,seed)
    dom=pd.read_csv(out/"domain_edge_counts.csv",index_col=0)
    labels={
        "behavioural":"Behavioural","earth_environment":"Earth & environment",
        "formal":"Formal / quantitative","life":"Life","physical":"Physical"
    }
    fig,ax=plt.subplots(figsize=(7.5,5.4))
    image=ax.imshow(np.log1p(dom),cmap="Blues")
    for i in range(len(dom)):
        for j in range(len(dom.columns)):
            value=dom.iat[i,j]
            ax.text(j,i,f"{value:,}",ha="center",va="center",
                    color="white" if np.log1p(value)>.68*image.norm.vmax else "#17273a")
    ax.set_xticks(range(len(dom.columns)),[labels[k] for k in dom.columns],rotation=30,ha="right")
    ax.set_yticks(range(len(dom)),[labels[k] for k in dom.index])
    ax.set(xlabel="Postrequisite domain",ylabel="Prerequisite domain",title="Science LCC · Verified course edges by domain")
    exporter(fig,folder,"science_domain_edges")


def calculate(output, replicas, seed):
    """Use the shared Section II–V routines with freshly calculated Science inputs."""
    full=build(output)
    for path in ("figures","rankings","reduced_hierarchies"):
        (output/path).mkdir(exist_ok=True)
    lcc=full.subgraph(min(nx.weakly_connected_components(full),key=lambda c:(-len(c),min(c)))).copy()
    for graph in (full,lcc):
        for code,node in graph.nodes(data=True):
            node.update(area=node["subject_code"],campus="A&S catalogue",level=str(int(code[3])*100),
                        in_lcc=code in lcc)
    attrs=pd.DataFrame.from_dict(dict(lcc.nodes(data=True)),orient="index")
    attrs.index.name="code"
    scores,pr_check=centralities(lcc)
    scores=scores.join(attrs[["title","area","level","domain"]])
    scores.index.name="code"
    scores.to_csv(output/"course_centralities.csv")
    degree=degrees(scores,lcc.number_of_edges(),output)
    overlap=rankings(scores,output/"rankings")
    fits=[]
    for i,measure in enumerate(DEGREES):
        result=bootstrap(scores[measure].to_numpy(),replicas,seed+i,output/".tail_cache")
        interval=binomtest(result["exceedances"],replicas).proportion_ci()
        fits.append(dict(measure=measure,**result,mc_ci95_low=interval.low,mc_ci95_high=interval.high,
                         decision="reject" if result["p_boot"]<.1 else "fail_to_reject"))
    fit_table=pd.DataFrame(fits).set_index("measure")
    fit_table.to_csv(output/"power_law_fits.csv")
    levels,frame,blocks,hidden=write_hierarchies(lcc,attrs,output)
    frame.stratum.value_counts().sort_index().rename("courses").to_csv(output/"strata_sizes.csv",index_label="stratum")
    export_graphs(full,lcc,scores,levels,output)
    cycles=cycle_evidence(full)
    write_json(output/"cycles.json",cycles)
    subject_graph,subject_matrix,area=analyze_groups(lcc,"area",output)
    cliques=area["maximum_mutual_cliques"]
    area["maximum_clique_size"]=max(map(len,cliques),default=0)
    write_json(output/"maximum_mutual_cliques.json",cliques)
    summary=dict(
        full=profile(full),lcc=profile(lcc),degree=degree,power_law=fits,pagerank_validation=pr_check,
        strata=int(frame.stratum.max()),scc_blocks=blocks,cyclic_components=cycles,hidden_candidates=hidden,
        area=area,rankings_top20_overlap=overlap,seed=seed,replicas=replicas,
        science_graph_sha256=hashlib.sha256((output/"verified_science_input.graphml").read_bytes()).hexdigest(),
        top_courses={name:dict(code=table.index[0],score=table[name].iloc[0])
                     for name in METRICS for table in (ranking(scores,name),)},
    )
    write_json(output/"summary.json",json_values(summary))
    answer(full,lcc,scores,summary,output)
    print("Science scope, graph and analysis verified",flush=True)
    plots(full,lcc,scores,fit_table,frame,subject_graph,subject_matrix,output,seed)
    print("Science figures exported",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT)
    parser.add_argument("--bootstrap",type=int,default=1000)
    parser.add_argument("--seed",type=int,default=221001)
    args=parser.parse_args()
    if args.bootstrap<1:
        parser.error("--bootstrap must be positive")
    calculate(args.output,args.bootstrap,args.seed)

