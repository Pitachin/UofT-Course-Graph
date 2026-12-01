"""Build an induced Science graph and retain the excluded boundary of Possible."""
import csv
import hashlib
from collections import Counter
from pathlib import Path

import networkx as nx

from audit import OUT, write_csv
from catalogue import heading, comparable, text
from possible_review import OUTPUT
from sources import MANIFEST, Evidence, read_json, write_json

from scope import EXCEPTIONS, classify, review_map

ROOT = Path(__file__).resolve().parent


def catalogue_descriptions(courses):
    """Read course titles and descriptions from the previously verified offline HTML."""
    evidence = Evidence(offline=True)
    pages = {}
    for course in courses:
        url = course["page"]
        if url not in pages:
            soup = evidence.get(url)
            rows = {}
            for card in soup.select(".view-content > .views-row"):
                code,title,_ = heading(card.select_one(".js-views-accordion-group-header"))
                rows[code]=(title,text(card.select_one(".views-field-body .field-content")) or "")
            pages[url]=rows
        code=course["code"]
        title,description=pages[url][code]
        if comparable(title)!=comparable(course["title"]):
            raise ValueError(f"Course description no longer matches the saved listing: {code}")
        yield course,description,evidence.rows[url]["sha256"]


def build(out=ROOT):
    """Classify all nodes and verify that the emitted graph is exactly induced."""
    out.mkdir(parents=True,exist_ok=True)
    nodes = OUT/"courses.json"
    graph_path = OUTPUT/"possible.graphml"
    edges_path = OUTPUT/"possible_edges.csv"
    parent = nx.read_graphml(graph_path)
    approvals = review_map()
    courses = read_json(nodes)
    codes = {row["code"] for row in courses}
    assert len(codes)==len(courses) and codes==set(parent)
    assert (set(approvals)|set(EXCEPTIONS))<=codes and not set(approvals).intersection(EXCEPTIONS)
    selected,decisions = {},{}
    for row,description,digest in catalogue_descriptions(courses):
        code = row["code"]
        include,domain,method,reason = classify(row,description,approvals)
        decision = {
            "code":code,"title":row["title"],"subject_code":row["subject_code"],"included":include,
            "domain":domain,"method":method,"reason":reason,
            "official_areas":" | ".join(sorted({unit["area"] for unit in row["academic_units"]})),
            "official_area_urls":" | ".join(sorted({unit["url"] for unit in row["academic_units"]})),
            "catalogue_page":row["page"],"course_url":row["course_url"],
            "evidence_sha256":digest,"catalogue_description":description,
        }
        decisions[code] = decision
        if include:
            selected[code] = dict(row, science=decision)
    fields=tuple(next(iter(decisions.values())))
    ordered=sorted(decisions.values(),key=lambda d:d["code"])
    for name,items in [
        ("scope_decisions.csv",ordered),("included_courses.csv",[r for r in ordered if r["included"]]),
        ("excluded_courses.csv",[r for r in ordered if not r["included"]])
    ]:
        write_csv(out/name,items,fields)
    write_json(out/"courses.json", [selected[code] for code in sorted(selected)])
    g = parent.subgraph(selected).copy()
    nx.set_node_attributes(g,{n:selected[n]["science"]["domain"] for n in selected},"domain")
    nx.set_node_attributes(g,{n:selected[n]["science"]["method"] for n in selected},"scope_method")
    with edges_path.open(newline="",encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows)==parent.number_of_edges() and {(r["source"],r["target"]) for r in rows}==set(parent.edges)
    internal,boundary = [],[]
    for row in rows:
        u,v = row["source"],row["target"]
        keep_u,keep_v = u in selected,v in selected
        if keep_u and keep_v:
            internal.append(row)
            g[u][v].update(evidence_clause=row["prerequisite"],certificate=row["certificate"])
        if keep_u!=keep_v:
            boundary.append(dict(**row,science_endpoint=u if keep_u else v,
                                 excluded_endpoint=v if keep_u else u,
                                 direction="science_to_excluded" if keep_u else "excluded_to_science",
                                 excluded_scope_reason=decisions[v if keep_u else u]["reason"]))
    assert len(internal)==g.number_of_edges()
    write_csv(out/"edges.csv",internal,tuple(rows[0]))
    write_csv(out/"boundary_edges.csv",boundary,tuple(boundary[0]))
    nx.write_graphml(g,out/"verified_science_input.graphml")
    counts=Counter(r["subject_code"] for r in selected.values())
    write_csv(out/"included_subject_counts.csv",
              [dict(subject_code=k,courses=v) for k,v in sorted(counts.items())],("subject_code","courses"))
    summary=dict(
        catalogue_courses=len(courses),science_courses=len(g),excluded_courses=len(courses)-len(g),
        science_edges=g.number_of_edges(),boundary_edges=len(boundary),
        boundary_directions=dict(Counter(row["direction"] for row in boundary)),
        decision_counts=dict(Counter(row["method"] for row in ordered)),
        domain_counts=dict(Counter(x["domain"] for x in ordered if x["included"])),
        sources_sha256={str(p.relative_to(ROOT.parent)):hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in (nodes,graph_path,edges_path,MANIFEST)}
    )
    write_json(out/"scope_summary.json",summary)
    return g

