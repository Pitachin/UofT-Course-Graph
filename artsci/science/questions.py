"""Measure the Science research questions and the comparison with the parent graph."""
from collections import Counter
import math

import networkx as nx
import pandas as pd

from analyze_possible import json_values
from paper_methods.metrics import ranking
from possible_review import OUTPUT
from sources import read_json, write_json


def reach(graph, subjects):
    """Count courses reachable from the named subject series along graph paths."""
    origin={n for n,d in graph.nodes(data=True) if d["subject_code"] in subjects}
    reached=set(nx.multi_source_dijkstra_path_length(graph,origin,weight=None))-origin
    other_subjects={graph.nodes[n]["subject_code"] for n in reached}-set(subjects)
    return dict(source_courses=len(origin),reachable_other_courses=len(reached),
                reachable_other_subjects=len(other_subjects),
                pct_of_non_origin_courses=100*len(reached)/(len(graph)-len(origin)))


def domain_counts(graph, out):
    """Tabulate direct links between course-level science domains and retain cross-edge identities."""
    groups=sorted({graph.nodes[n]["domain"] for n in graph})
    domain={n:d["domain"] for n,d in graph.nodes(data=True)}
    mat=pd.DataFrame(0,index=groups,columns=groups)
    rows=[]
    for u,v in graph.edges:
        a,b=domain[u],domain[v]
        mat.at[a,b]+=1
        if a!=b:
            rows.append(dict(source=u,target=v,source_domain=a,target_domain=b,
                             source_subject=graph.nodes[u]["subject_code"],target_subject=graph.nodes[v]["subject_code"],
                             catalogue=graph.edges[u,v]["url"]))
    mat.to_csv(out/"domain_edge_counts.csv",index_label="source_domain")
    cross=pd.DataFrame(rows)
    cross.to_csv(out/"cross_domain_edges.csv",index=False)
    assert mat.to_numpy().sum()==graph.number_of_edges()
    natural={"physical","earth_environment"}
    pair_counts=Counter()
    for row in rows:
        if ({row["source_domain"],row["target_domain"]}&natural) and "life" in {row["source_domain"],row["target_domain"]}:
            pair_counts[row["source_subject"],row["target_subject"]]+=1
    return dict(physical_to_life=int(mat.at["physical","life"]),life_to_physical=int(mat.at["life","physical"]),
                earth_environment_to_life=int(mat.at["earth_environment","life"]),
                life_to_earth_environment=int(mat.at["life","earth_environment"]),
                strongest_natural_life_subject_links=[
                    dict(source=a,target=b,edges=n) for (a,b),n in sorted(pair_counts.items(),key=lambda x:(-x[1],x[0]))[:10]
                ])


def compare_parent(science, out):
    """Compare graph sizes and matched statistics with saved, independent A&S results."""
    parent=read_json(OUTPUT/"analysis/summary.json")
    rows=[]
    for scope in ("full","lcc"):
        for metric in ("nodes","edges","density","isolates","isolate_pct","weak_components"):
            rows.append(dict(scope=scope,metric=metric,science=science[scope][metric],arts_science=parent[scope][metric]))
    for key in ("mean_in","one_or_two_in_pct","zero_out_pct"):
        rows.append(dict(scope="lcc",metric=key,science=science["degree"][key],arts_science=parent["degree"][key]))
    for key in ("degree_correlation","pr_betweenness_correlation"):
        rows.append(dict(scope="lcc",metric=key,science=science["degree"][key]["r"],arts_science=parent["degree"][key]["r"]))
    for key in ("strata","hidden_candidates"):
        rows.append(dict(scope="lcc",metric=key,science=science[key],arts_science=parent[key]))
    for item,base in zip(science["power_law"],parent["power_law"]):
        assert item["measure"]==base["measure"]
        rows.append(dict(scope="lcc",metric=item["measure"]+"_p_boot",science=item["p_boot"],arts_science=base["p_boot"]))
    pd.DataFrame(rows).to_csv(out/"comparison.csv",index=False)
    return parent


def answer(full,lcc,scores,summary,out):
    """Measure reach, bridge centrality and the directions of the requested relationships."""
    group=out/"interdependence/area"
    areas=pd.read_csv(group/"rankings.csv").set_index("group")
    counts=pd.read_csv(group/"counts.csv",index_col=0)
    inverse=pd.read_csv(group/"inverse_surprisal.csv",index_col=0)
    subjects=["MAT","CSC","STA"]
    triplet=[]
    for a in subjects:
        for b in subjects:
            if a!=b:
                triplet.append(dict(source=a,target=b,edges=int(counts.at[a,b]),inverse_surprisal=float(inverse.at[a,b])))
    pd.DataFrame(triplet).to_csv(out/"math_csc_sta_dependencies.csv",index=False)
    focus={}
    for subject in subjects:
        top = ranking(scores[scores.area==subject],"betweenness").iloc[0]
        stats=areas.loc[subject,["courses","in_degree","out_degree","pagerank_paper","betweenness",
                                  "rank_out_degree","rank_pagerank_paper","rank_betweenness"]].to_dict()
        focus[subject]=dict(**stats,reach_lcc=reach(lcc,[subject]),reach_full=reach(full,[subject]),
                            top_betweenness_course=top.name,top_betweenness=float(top.betweenness),
                            subjects_requiring_input=sorted(counts.columns[(counts.loc[subject]>0)&(counts.columns!=subject)].tolist()))
    bridge=domain_counts(lcc,out)
    compare_parent(summary,out)
    result=dict(subjects=focus,math_plus_apm_reach_lcc=reach(lcc,["MAT","APM"]),triplet=triplet,natural_science_links=bridge,
                top_pagerank=ranking(scores,"pagerank_paper").head(10).reset_index()[["code","title","area","pagerank_paper"]].to_dict("records"))
    write_json(out/"research_questions.json",json_values(result))
    return result

