"""Build Arts & Science data-quality outputs from cached official catalogue pages."""
import argparse
import csv
import hashlib
import io
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

import networkx as nx

from catalogue import CODE, FIELDS, comparable, field_values, inventory, text
from logic import formula, interpret, leaves
from sources import BASE, HERE, MANIFEST, SAMPLES, Evidence, read_json, write_json

ROOT = HERE.parent
OUT = HERE / "output"
LOCAL_CODE = re.compile(r"[A-Z]{3}\d{3}[HY][01]")
# A suffix-free identifier is a candidate for review, never an inferred node.
PARTIAL_CODE = re.compile(r"\b[A-Z]{3,4}\s?\d{3,4}(?:[HY])?\b")
CAMPUSES = {"utm", "utsc"}
UNIT_DIRECTORY = "https://www.vpacademic.utoronto.ca/academic-units/academic-unit-list-departments-edus/"
REL_FIELDS = ("prereq", "corequisite", "exclusion", "recommended")


def catalogues():
    """Index exact course codes across saved UofT catalogues for scope checks only."""
    locations = defaultdict(set)
    for path in sorted((ROOT / "data/raw").glob("*_raw.json")):
        catalogue = path.stem.removesuffix("_raw").replace("art&sci", "artsci")
        for row in read_json(path):
            locations[row["code"]].add(catalogue)
    return locations


def matches(raw):
    """Yield full mentions plus distinct incomplete course-code candidates."""
    full = list(CODE.finditer(raw))
    partial = [m for m in PARTIAL_CODE.finditer(raw)
               if not any(a.start() < m.end() and m.start() < a.end() for a in full)]
    return sorted([*full, *partial], key=lambda m:m.start())


def current_scope(code, data, aliases, where, urls, checked):
    """Classify using exact IDs, official historical labels, or official reference hosts."""
    if code in data:
        return "inside_artsci", []
    if code in aliases:
        return ("historical_split_or_shared" if len(aliases[code]) > 1 else "historical_previous_number",
                sorted(aliases[code]))
    hosts = {urlsplit(url).hostname for url in urls}
    catalogues = where[code] | {
        host.split(".")[0] for host in hosts if host and host.endswith(".utoronto.ca")
        and ("calendar" in host or "academic-guide" in host)
    }
    if catalogues & CAMPUSES:
        return "outside_artsci_other_campus", []
    if catalogues - {"artsci"}:
        return "outside_artsci_other_division", []
    if "artsci" in catalogues:
        return checked.get(code, "artsci_link_absent_from_inventory"), []
    if not CODE.fullmatch(code) or (re.fullmatch(r"[A-Z]{3}\d{3}[HY]",code) and code!="KPE433H"):
        return "incomplete_code_candidate", []
    if code.endswith(("H5","Y5","H3","Y3")):
        return "other_campus_suffix_unverified", []
    return "unmatched_full_code", []


def check_unlisted_details(ev, data):
    """Read cached target pages for references absent from the search inventory."""
    checked = {}
    for url, entry in ev.rows.items():
        if not url.startswith(BASE + "/course/"):
            continue
        name = urlsplit(url).path.rsplit("/",1)[-1].upper()
        if name in data:
            continue
        page = ev.get(url, allow_missing=True)
        title = text(page.select_one("h1.page-title")) if page else None
        if entry["status"] in (404,410):
            classification = "artsci_detail_not_found"
        elif urlsplit(entry["url"]).path.rstrip("/") == "/course-not-in-calendar":
            classification = "artsci_explicitly_not_current"
        elif title and title.startswith(name + ":"):
            classification = "artsci_detail_live_unlisted"
        else:
            classification = "artsci_detail_mismatch"
        checked[name] = dict(classification=classification,status=entry["status"],title=title,
                             requested=url,resolved=entry["url"])
    return checked


def department_directory(ev):
    """Map eponymous programme areas to corroborated official A&S departments."""
    if UNIT_DIRECTORY not in ev.rows:
        return {}
    directory = {}
    for tr in ev.get(UNIT_DIRECTORY).select("tr"):
        cells = [text(td) for td in tr.select("td")]
        if len(cells)<3 or cells[:2]!=["Faculty of Arts and Science","Department"]:
            continue
        name = cells[2]
        if "Department of " in name:
            directory[name.split("Department of ",1)[1].casefold()] = name
    return directory


def detail_check(ev, row):
    """Compare fields and links from a course detail page with its search card."""
    url = row["course_url"]
    soup = ev.get(url, allow_missing=True)
    if soup is None:
        return dict(code=row["code"],url=url,status=ev.rows[url]["status"],differences=["missing"])
    heading = text(soup.select_one("h1.page-title")) or ""
    values, links = field_values(soup, detail=True)
    differences = [k for k,v in values.items() if comparable(v)!=comparable(row[k])]
    differences += [f"{k}_links" for k,v in links.items() if v!=row["links"][k]]
    if heading != f'{row["code"]}: {row["title"]}':
        differences.append("heading")
    return dict(code=row["code"],url=url,status=200,title=heading,differences=differences,fields=values)


def write_csv(path, rows, fields):
    """Export stable CSVs with a header even when there are no rows."""
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer,fieldnames=fields,extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    temp = path.with_suffix(".tmp")
    temp.write_text(buffer.getvalue(),encoding="utf-8")
    temp.replace(path)


def audit(data, snapshot, ev):
    """Clean scope, retain provenance and build the directed projection for validation."""
    where = catalogues()
    directory = department_directory(ev)
    checked = check_unlisted_details(ev, data)
    checked_scopes = {c:v["classification"] for c,v in checked.items()}
    aliases = defaultdict(set)
    scope_excluded = [code for code in data if not LOCAL_CODE.fullmatch(code)]
    for code in scope_excluded:
        del data[code]
    for code,row in data.items():
        row["other_catalogues"] = sorted(where[code] - {"artsci"})
        row["cross_listed_in_other_catalogues"] = bool(row["other_catalogues"])
        row["subject_code"] = code[:3]
        row["campus_code_suffix"] = code[-1]
        row["department_candidates"] = []
        for unit in row["academic_units"]:
            unit["department_evidence"] = [unit["url"]] if unit["department"] else []
            official = directory.get(unit["area"].casefold())
            if official:
                unit["department"] = official
                unit["department_evidence"] = [unit["url"], UNIT_DIRECTORY]
            if unit["department"]:
                row["department_candidates"].append(unit["department"])
        row["department_candidates"] = sorted(set(row["department_candidates"]))
        row["previous_codes"] = sorted(set(CODE.findall(row["previous"] or "")))
        for old in row["previous_codes"]:
            aliases[old].add(code)

    baseline = {r["code"]:r for r in read_json(ROOT/"data/uoft_structured.json")["courses"] if r["code"] in data}
    graph = nx.DiGraph()
    graph.add_nodes_from(data)
    records, field_review, loops = [], [], []
    for code,row in data.items():
        semantic, clauses = interpret(row,baseline.get(code,{}))
        row["prerequisite_logic"] = semantic
        row["other_requirement_logic"] = {
            field:{
                "expression":formula(row[field]),
                "mention_count":len(matches(row[field] or "")),
                "status":("recommended_in_corequisite_field" if field=="corequisite" and
                          re.search(r"\brecommended\b", row[field] or "", re.I) else field)
            } for field in REL_FIELDS if field!="prereq"
        }
        prior = baseline.get(code,{}).get("requirements",{}).get("prereq",{})
        if row["prereq"] != baseline.get(code,{}).get("prereq"):
            prior = {}
        old_refs = {(r["code"],tuple(r["span"])):r for r in prior.get("references",[])}
        for field in REL_FIELDS:
            raw = row[field] or ""
            if not raw:
                continue
            found = matches(raw)
            if field=="prereq" and (not found or semantic["method"]=="unparsed"
                                   or semantic.get("inherited_status")=="review"):
                field_review.append(dict(code=code,method=semantic["method"],features=semantic["features"],
                                         issues=semantic["inherited_issues"],raw=raw,url=row["page"],
                                         no_course_code=not found))
            for match in found:
                source = "".join(match.group().split()).upper()
                span = match.span()
                urls = sorted({link["url"] for link in row["links"][field]
                               if comparable(link["literal"]).upper()==source})
                scope, replacements = current_scope(source,data,aliases,where,urls,checked_scopes)
                prior_ref = old_refs.get((source,span),{}) if field=="prereq" else {}
                clause = next((c for c in clauses.get(source,[]) if c["span"]==list(span)),None) if field=="prereq" else None
                if field=="prereq":
                    override = semantic["inline_non_prerequisites"].get(str(span[0]))
                    if override:
                        clause = None
                    role = override or (clause["role"] if clause else prior_ref.get("role","unresolved"))
                    if not clause and role=="requirement":
                        role = "unresolved_requirement_scope"
                else:
                    role = row["other_requirement_logic"][field]["status"]
                eligible = bool(clause and field=="prereq" and CODE.fullmatch(source) and scope!="incomplete_code_candidate")
                included = eligible and scope=="inside_artsci"
                record = dict(source=source,target=code,field=field,literal=match.group(),start=span[0],end=span[1],
                              role=role,scope=scope,source_catalogues=sorted(where[source]),urls=urls,detail_evidence=checked.get(source),
                              possible_current_codes=replacements,relation_confirmed=eligible,included=included,
                              page=row["page"],prior_status=prior_ref.get("catalogue_status"),clause=clause)
                records.append(record)
                if source==code and field=="prereq":
                    loops.append(record)
                if included:
                    if not graph.has_edge(source,code):
                        graph.add_edge(source,code,mentions=[])
                    graph[source][code]["mentions"].append(record)

    details = [detail_check(ev,data[c]) for c in [*SAMPLES,*snapshot["search_only"],"FOR410H1","HIS394H1","HIS481H1"]
               if c in data and data[c]["course_url"] in ev.rows]
    cyclic = []
    for group in nx.strongly_connected_components(graph):
        if len(group)>1:
            sub = graph.subgraph(group)
            cyclic.append(dict(courses=sorted(group),cycle=nx.find_cycle(sub),
                               edges=[dict(source=a,target=b,mentions=d["mentions"],prerequisite=data[b]["prereq"])
                                      for a,b,d in sorted(sub.edges(data=True))]))
    cyclic.sort(key=lambda x:x["courses"])

    edges = [dict(source=a,target=b,roles=sorted({r["role"] for r in d["mentions"]}),
                  prerequisite=data[b]["prereq"],url=data[b]["page"])
             for a,b,d in sorted(graph.edges(data=True))]
    assert all(r["field"]=="prereq" and r["scope"]=="inside_artsci" for r in records if r["included"])
    assert sum(len(d["mentions"]) for _,_,d in graph.edges(data=True))==sum(r["included"] for r in records)

    pre = [r for r in records if r["field"]=="prereq"]
    def pairs(rows):
        return {(r["source"],r["target"]) for r in rows}
    def count_by(key, rows):
        values=sorted({r[key] for r in rows})
        return {v:len(pairs(r for r in rows if r[key]==v)) for v in values}
    unknown = [r for r in pre if r["scope"] not in {"inside_artsci","outside_artsci_other_campus","outside_artsci_other_division"}]
    crossing = [r for r in pre if r["relation_confirmed"]]
    stats = {
        "previous_raw_rows":snapshot["old_rows"],"current_raw_rows":sum(p["rows"] for p in snapshot["pages"]),
        "search_pages":len(snapshot["pages"]),"program_area_pages":len(snapshot["section_inventory"]),
        "current_unique_courses":len(data),"excluded_code_anomalies":scope_excluded,
        "cross_listed_courses":sum(r["cross_listed_in_other_catalogues"] for r in data.values()),
        "courses_with_prerequisite_text":sum(bool(r["prereq"]) for r in data.values()),
        "courses_with_published_prerequisite":sum(bool(r["prereq"]) and r["prerequisite_logic"]["method"]!="explicit_none"
            for r in data.values()),
        "courses_with_internal_prerequisite_edge":sum(degree>0 for _,degree in graph.in_degree),
        "courses_with_corequisite_text":sum(bool(r["corequisite"]) for r in data.values()),
        "courses_with_exclusion_text":sum(bool(r["exclusion"]) for r in data.values()),
        "courses_with_recommended_text":sum(bool(r["recommended"]) for r in data.values()),
        "courses_with_previous_number":sum(bool(r["previous"]) for r in data.values()),
        "course_counts_by_subject":dict(sorted(Counter(r["subject_code"] for r in data.values()).items())),
        "prerequisite_method":dict(Counter(r["prerequisite_logic"]["method"] for r in data.values())),
        "department_unverified":sum(not r["department_candidates"] for r in data.values()),
        "no_named_course_code_in_prereq":sum(r["no_course_code"] for r in field_review),
        "prerequisite_pair_counts_by_scope":count_by("scope",pre),
        "confirmed_prerequisite_pairs_by_scope":count_by("scope",crossing),
        "unmatched_prerequisite_pairs":len(pairs(unknown)),
        "in_scope_unresolved_role_pairs":len(pairs(r for r in pre if r["scope"]=="inside_artsci"
            and not r["relation_confirmed"] and r["role"] in {"unresolved","unresolved_requirement_scope"})),
        "internal_directed_edges":len(edges),"projected_edge_counts_by_role":count_by("role",[r for r in pre if r["included"]]),
        "cross_unit_edges_with_disjoint_verified_candidates":sum(
            bool(data[a]["department_candidates"] and data[b]["department_candidates"]) and
            set(data[a]["department_candidates"]).isdisjoint(data[b]["department_candidates"])
            for a,b in graph.edges),
        "isolated_nodes":nx.number_of_isolates(graph),
        "self_mention_pairs":len(pairs(loops)),"confirmed_self_prerequisite_pairs":len(pairs(r for r in loops if r["relation_confirmed"])),
        "multi_course_strong_components":len(cyclic),"projection_is_dag":nx.is_directed_acyclic_graph(graph),
        "catalogue_detail_checks":len(details),"detail_discrepancies":sum(bool(r["differences"]) for r in details)
    }
    OUT.mkdir(exist_ok=True)
    write_json(OUT/"catalogue_inventory.json",snapshot)
    write_json(OUT/"courses.json",list(data.values()))
    write_json(OUT/"prerequisite_review.json",field_review)
    write_json(OUT/"self_references.json",loops)
    write_json(OUT/"unlisted_course_checks.json",checked)
    write_json(OUT/"cycles.json",cyclic)
    write_json(OUT/"detail_checks.json",details)
    write_json(OUT/"historical_numbers.json",
               {c:dict(current_listings=sorted(values),still_in_artsci=c in data) for c,values in sorted(aliases.items())})
    write_json(OUT/"reference_occurrences.json",records)
    cols = ("source","target","field","literal","start","end","role","scope","relation_confirmed","included","page","urls","possible_current_codes")
    write_csv(OUT/"prerequisite_reference_review.csv",
              [r for r in pre if not r["included"]],cols)
    write_csv(OUT/"prerequisite_corequisite_collisions.csv",
              [dict(source=u,target=v,prerequisite=data[v]["prereq"],corequisite=data[v]["corequisite"],url=data[v]["page"])
               for u,v in sorted(pairs(pre) & pairs(r for r in records if r["field"]=="corequisite"))],
              ("source","target","prerequisite","corequisite","url"))
    write_csv(OUT/"internal_edges.csv",edges,("source","target","roles","prerequisite","url"))
    write_csv(OUT/"subject_counts.csv",[dict(subject=k,courses=v) for k,v in stats["course_counts_by_subject"].items()],
              ("subject","courses"))
    write_json(OUT/"summary.json",stats)
    inputs=[MANIFEST,ROOT/"data/uoft_structured.json",*sorted((ROOT/"data/raw").glob("*_raw.json"))]
    write_json(OUT/"input_sha256.json",{str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs})
    print({k:v for k,v in stats.items() if k!="course_counts_by_subject"})


def main():
    """Replay cached inventory or resume from the existing intermediate checkpoints."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume-inventory",type=Path,nargs=2,metavar=("COURSES","AUDIT"))
    args = parser.parse_args()
    ev = Evidence(offline=True)
    if args.resume_inventory:
        course_path, audit_path = args.resume_inventory
        data, snapshot = read_json(course_path),read_json(audit_path)
        assert list(range(len(snapshot["pages"])))==[p["page"] for p in snapshot["pages"]]
        assert all(p["url"] in ev.rows for p in snapshot["pages"])
        assert len(data)==sum(p["rows"] for p in snapshot["pages"])-len(snapshot["duplicates"])+len(snapshot["section_only"])
    else:
        data,snapshot = inventory(ev)
    audit(data,snapshot,ev)


if __name__ == "__main__":
    main()

