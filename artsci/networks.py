"""Reconcile the original projection and build two verified Arts & Science networks."""
import hashlib
import re
from collections import Counter, defaultdict

import networkx as nx

from audit import OUT, write_csv
from catalogue import CODE, field_values, comparable, heading
from network_logic import by_cohort, parse, classify_paths, issue_family, join
from sample_review import APPROVED, REVIEWS, REVIEWED_TEXT_SHA256
from sources import HERE, MANIFEST, Evidence, read_json, write_json

DEST = HERE / "networks"
UNRESOLVED = {"unresolved","unresolved_requirement_scope"}


def verify_samples(courses):
    """Verify the reviewed clauses against saved official detail or search HTML."""
    evidence = Evidence(offline=True)
    cached_lists = {}
    result = []
    for code, (stratum, verdict, note) in REVIEWS.items():
        row = courses[code]
        source = row["course_url"]
        if source in evidence.rows:
            page = evidence.get(source)
            value = field_values(page,detail=True)[0]["prereq"]
        else:
            source = row["page"]
            if source not in cached_lists:
                page = evidence.get(source)
                cached_lists[source] = {
                    heading(card.select_one(".js-views-accordion-group-header"))[0]:
                    field_values(card)[0]["prereq"] for card in page.select(".view-content > .views-row")
                }
            value = cached_lists[source][code]
        if comparable(value)!=comparable(row["prereq"]):
            raise ValueError(f"Sample evidence changed for {code}")
        digest = hashlib.sha256(row["prereq"].encode()).hexdigest()
        if digest != REVIEWED_TEXT_SHA256[code]:
            raise ValueError(f"Manual approval needs re-review for {code}")
        old = row["prerequisite_logic"]
        result.append(dict(code=code,stratum=stratum,verdict=verdict,reason=note,source=source,
                           html_sha256=evidence.rows[source]["sha256"],original=row["prereq"],
                           text_sha256=digest,
                           inherited=old["method"]=="text_matched_structured_snapshot",
                           inherited_expression=old["expression"],inherited_rules=old["rules"],
                           manually_approved=APPROVED.get(code)))
    return result


def explicit_certificates(courses, samples):
    """Require a full independent parse or a named, evidence-checked manual adjudication."""
    checked = {s["code"] for s in samples}
    results = {}
    for code,row in courses.items():
        raw = row["prereq"] or ""
        if not CODE.search(raw):
            continue
        if code in APPROVED:
            assert code in checked
            tags = defaultdict(set)
            for role, members in APPROVED[code].items():
                for member in members.split():
                    assert member in CODE.findall(raw),(code,member)
                    tags[member].add(role)
            results[code] = dict(method="manual_membership",model=None,tags=tags,mandatory=set())
            continue
        placement = re.fullmatch(rf"(.+) or placement in {re.escape(code)} based on the results of the French Placement Test\.?",
                                 raw)
        routes = parse(placement[1]) if placement else None
        if routes:
            tree = join("any",[routes,{"type":"condition","kind":"placement","text":raw[len(placement[1]):]}])
        else:
            tree = parse(raw) or by_cohort(raw)
        if tree:
            tags, mandatory = classify_paths(tree)
            assert set(tags)<=set(x.upper() for x in CODE.findall(raw))
            results[code] = dict(method="independent_complete_expression",
                                 model=tree,tags=tags,mandatory=mandatory)
    return results


def pair_category(tags, indispensable):
    """Report an exclusive headline category and preserve secondary tags separately."""
    if indispensable:
        return "mandatory"
    if tags & {"conditional","conditional_substitution"}:
        return "conditional"
    if "credit_pool_member" in tags:
        return "credit_pool_member"
    return "alternative"


def reconcile(courses, occurrences, certificates):
    """Reconcile legacy counts and classify the same pair universe under stricter semantics."""
    pairs = defaultdict(list)
    corequisites = set()
    for record in occurrences:
        u,v = record["source"],record["target"]
        if record["field"]=="prereq" and record["scope"]=="inside_artsci":
            pairs[u,v].append(record)
        if record["field"]=="corequisite":
            corequisites.add((u,v))
    decisions, rows = [], []
    old_counts = Counter()
    for (source,target), mentions in sorted(pairs.items()):
        row = courses[target]
        raw = row["prereq"]
        certificate = certificates.get(target,{})
        tags = certificate.get("tags",{}).get(source,set())
        legacy_included = any(m["included"] for m in mentions)
        legacy_unconfirmed = any(m["role"] in UNRESOLVED and not m["relation_confirmed"] for m in mentions)
        old_counts[("in" if legacy_included else "out")+("_contains_unresolved" if legacy_unconfirmed else "_no_unresolved")] += 1
        mandatory = source in certificate.get("mandatory",set())
        disqualified = all(m["role"] in {"recommended_inline","concurrent_or_prior","recommended",
                                         "excluded_from_pool","historical_alias","substitution_target"}
                           for m in mentions)
        family = issue_family(raw, mentions)
        if target=="ECO475H1" and source=="STA302H1":
            disqualified,family = True,"explicitly_not_accepted"
        context_only = (
            r"placement in |permission of the |take |before |requirement for |Note that "
        )
        if source==target and all(
            re.search(context_only+r"$",raw[:m["start"]],re.I) for m in mentions
        ):
            disqualified,family = True,"self_reference_is_context_only"
        if disqualified:
            status = "non_strict_or_non_prerequisite"
        elif source==target:
            status = "unconfirmed"
        elif tags and (source,target) in corequisites:
            status,family = "unconfirmed","also_listed_as_corequisite"
        elif tags:
            status = pair_category(tags,mandatory)
            family = ""
        else:
            status = "unconfirmed"
        result = dict(source=source,target=target,classification=status,reason=family,
                      earlier_edge=legacy_included,earlier_unconfirmed=legacy_unconfirmed,
                      possible=status not in {"unconfirmed","non_strict_or_non_prerequisite"},
                      mandatory=status=="mandatory",tags=" | ".join(sorted(tags)),
                      certificate=certificate.get("method",""),url=row["page"],
                      prerequisite=raw)
        rows.append(result)
        if legacy_unconfirmed or not result["possible"]:
            decisions.append(dict(**result,mentions=mentions))
    return rows,decisions,old_counts


def make_network(rows, courses, kind, folder):
    """Export edges, the directed graph, membership, and original evidence of cycles."""
    graph = nx.DiGraph()
    graph.add_nodes_from((code,dict(title=row["title"], subject_code=row["subject_code"],
                                   url=row["course_url"])) for code,row in courses.items())
    present = [row for row in rows if row[kind]]
    for row in present:
        graph.add_edge(row["source"],row["target"],classification=row["classification"],url=row["url"])
    components = sorted(nx.weakly_connected_components(graph),key=lambda v:(-len(v),min(v)))
    largest = graph.subgraph(components[0])
    cyclic = [sorted(group) for group in nx.strongly_connected_components(graph)
              if len(group)>1 or any(graph.has_edge(n,n) for n in group)]
    evid = []
    for members in sorted(cyclic):
        sub = graph.subgraph(members)
        evid.append(dict(members=members,example=nx.find_cycle(sub, source=members[0]),
                         edges=[r for r in present if sub.has_edge(r["source"],r["target"])]))
    nx.set_node_attributes(graph,{c:c in largest for c in graph},"in_lcc")
    write_csv(folder/(kind+"_edges.csv"),present,
              ("source","target","classification","tags","certificate","url","prerequisite"))
    write_csv(folder/(kind+"_lcc.csv"),[{"code":c} for c in sorted(largest)],("code",))
    nx.write_graphml(graph,folder/(kind+".graphml"))
    write_json(folder/(kind+"_cycles.json"),evid)
    return dict(nodes=len(graph),edges=graph.number_of_edges(),isolates=nx.number_of_isolates(graph),
                isolate_pct=100*nx.number_of_isolates(graph)/len(graph),weak_components=len(components),
                density=nx.density(graph),sources=sum(i==0 for _,i in graph.in_degree()),
                sinks=sum(i==0 for _,i in graph.out_degree()),
                component_size_frequency=dict(sorted(Counter(map(len,components)).items())),
                lcc_nodes=len(largest),lcc_edges=largest.number_of_edges(),
                lcc_node_pct=100*len(largest)/len(graph),
                lcc_edge_pct=100*largest.number_of_edges()/graph.number_of_edges() if graph.number_of_edges() else 0,
                is_dag=not cyclic,self_loops=nx.number_of_selfloops(graph),
                cyclic_components=len(cyclic),cyclic_courses=sum(map(len,cyclic)))


def main():
    """Run as an offline second pass. Leave the original audit and its results intact."""
    courses = {r["code"]:r for r in read_json(OUT/"courses.json")}
    occurrences = read_json(OUT/"reference_occurrences.json")
    samples = verify_samples(courses)
    certificates = explicit_certificates(courses,samples)
    rows,decisions,old_counts = reconcile(courses,occurrences,certificates)
    for row in rows:
        assert not row["mandatory"] or row["possible"]
    assert all(any(r["source"]==u and r["target"]==v and r["possible"] for r in rows)
               for u,v in (("HIS481H1","HIS394H1"),("HIS394H1","HIS481H1")))

    DEST.mkdir(exist_ok=True)
    write_json(DEST/"sample_reviews.json",samples)
    write_json(DEST/"course_certificates.json",
               {c:dict(method=value["method"],model=value["model"],possible={k:sorted(v) for k,v in value["tags"].items()},
                       mandatory_before_scope_filter=sorted(value["mandatory"]),
                       prerequisite=courses[c]["prereq"],url=courses[c]["page"]) for c,value in sorted(certificates.items())})
    write_csv(DEST/"all_internal_pairs.csv",rows,tuple(rows[0]))
    write_csv(DEST/"unconfirmed_pairs.csv",
              [r for r in rows if r["classification"]=="unconfirmed"],tuple(rows[0]))
    write_json(DEST/"review_evidence.json",decisions)
    stats = dict(
        legacy_counts=dict(old_counts), internal_pairs=len(rows),
        legacy_edges_by_reviewed_category=dict(Counter(r["classification"] for r in rows if r["earlier_edge"])),
        all_pairs_by_category=dict(Counter(r["classification"] for r in rows)),
        earlier_unconfirmed_by_new_category=dict(Counter(r["classification"] for r in rows if r["earlier_unconfirmed"])),
        unconfirmed_by_reason=dict(Counter(r["reason"] for r in rows if r["classification"]=="unconfirmed")),
        original_unconfirmed_by_reason_and_classification=[
            dict(reason=reason,classification=status,pairs=count)
            for (reason,status),count in sorted(Counter(
                (r["reason"] or "source_verified",r["classification"]) for r in rows if r["earlier_unconfirmed"]).items())
        ],
        reviewed_sample=dict(Counter(r["stratum"] for r in samples if r["inherited"])),
        sample_verdicts=dict(Counter(r["verdict"] for r in samples if r["inherited"])),
        graph_stats={kind:make_network(rows,courses,kind,DEST) for kind in ("possible","mandatory")},
        certification_methods=dict(Counter(v["method"] for v in certificates.values())),
        inputs_sha256={str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in (OUT/"courses.json",OUT/"reference_occurrences.json",MANIFEST)}
    )
    write_json(DEST/"summary.json",stats)


if __name__=="__main__":
    main()

