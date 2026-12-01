"""Audit remaining internal pairs for Possible membership independently of Boolean precedence."""
import csv
import hashlib
import re
from collections import Counter, defaultdict

from audit import OUT, write_csv
from catalogue import CODE
from networks import DEST, make_network
from sources import HERE, MANIFEST, read_json, write_json

OUTPUT = HERE/"possible_research"
POOL = r"\b(?:credits?\s+(?:from|among)|(?:one|two|three|[123])(?: [A-Z]+)? courses? (?:from|in)|(?:one|two|three) of)\b"
NOTES = re.compile(r"\b(?:Notes?\s*:\s*|Further prerequisites\b|Students (?:who|must|will|should|may)|"
                   r"Life sciences students who|A minimum grade of \d+% is required in)",re.I)
TIMING = re.compile(r"\b(?:co-?requisites?|concurrent\w*|recommended|not accepted|excluded)\b",re.I)

# Dismantle only wording that establishes the paper's projected membership but not exact Boolean nesting.
QUALIFIERS = (
    r"Prerequisite for Faculty of Applied Science and Engineering students\s*:",
    r"\b(?:Rotman Commerce|Actuarial Science|For (?:Major|Specialist))\s*:",
    r"\b(?:enrolment in the PSY Research Specialist program|enrolled as (?:a )?year 4 student in the pharmaceutical chemistry specialist program)\b",
    r"\b(?:with a CGPA of (?:at least )?\d+(?:\.\d+)?|with (?:supervisor or )?(?:program administrator|supervisor) approval|"
    r"supervisor or program administrator approval|with supervisor approval|supervisor approval)\b",
    r"\bof the following(?: European History)? courses?\b|\bthe following European History courses?\b",
    r"\b(?:in statistics|in philosophy|based on previous language knowledge|full course in PHL,? CSC,? (?:or )?MAT)\b",
    r"\b(?:students are also required to complete|completion of)\b",
    r"\b(?:at least |any |an additional )?\d+(?:\.\d+)? (?:additional )?[A-Z]{3}(?:/[A-Z]{3})* credits?\b",
    r"\b\d+(?:\.\d+)? courses? \(in any field\) with at least \d+(?:\.\d+)? in philosophy\b",
    r"\b(?:in philosophy|in required courses|of additional courses? in [A-Z]{3}|the following(?: courses)?)\b",
    r"\b(?:Spanish|Portuguese) placement test\b|\bequivalent as determined by (?:the )?placement process\b",
    r"\bproficiency in C or C\+\+",
    r"\ban overall average of \d+% across all ECO courses taken\b",
    r"\b(?:completion of )?\d+(?:\.\d+)? credits?(?:\s+including|\s+in(?=\s+[A-Z]{3}\d))?\b",
    r"\b(?:(?:at least )?(?:one|two|three|[123])(?: [A-Z]{3})? courses? (?:from|in)|"
    r"(?:at least )?(?:one|two|three) of|a course in statistics from)\b",
    r"\b(?:from|among) (?:any of )?the following(?: (?:European History|History|statistics|mathematics) courses?)?\b",
    r"\bfrom (?:\d{3}-level French literature courses|any of the following courses)\b",
    r"\b(?:[A-Z]{3} credit|credits? of additional courses? in [A-Z]{3}|"
    r"in [A-Z]{3} at the \d{3}\+?-? level|from [A-Z]{3} at the \d{3}\+?-? level|"
    r"at the \d{3}\+?-? ?level|[A-Z]{3}\d{3}-series)\b",
    r"\b(?:with )?(?:a )?minimum(?: of| (?:mark|grade)(?: of)?)?\s+(?:at least )?\d{1,3}\s*%?(?:\s+in\b)?",
    r"\baverage of both must be \d{1,3}\s*%|\b\d{1,3}\s*%(?: or higher| minimum)?",
    r"\b(?:successfully complete(?:d)?|successful completion of|completed|including|from)\b",
    r"\b(?:or )?(?:other equivalent|their equivalent|equivalent preparation|any other relevant course|"
    r"similar courses in Engineering Science or Mathematics)\b",
    r"\b(?:by |with )?(?:the )?(?:permission|approval|consent) (?:from|of) (?:the )?"
    r"(?:instructor|department|chair|course coordinator|program administrator)\b",
    r"\bprogram administrator\b",
    r"\b(?:UTSC|UTM|APSC)\b",
    r"\bof which a 0\.5 credit is at the 300-level\b",
    r"\b(?:at least|plus|any)\b",
)

AFTER_LEVEL = re.compile(r",\s*of which a 0\.5 credit is at the [234]00-level\s*[. ]*$",re.I)
OPEN_EXTRA = re.compile(r"\s*\(\s*(?:note:\s*)?(?P<code>[A-Z]{3}\d{3}[HY][01])\s+"
                        r"(?:recommended|can be taken concurrently|may be taken as a co-requisite)\s*\)",re.I)


def mask(match):
    """Replace recognized non-course text without moving the bound source spans."""
    return " "*(match.end()-match.start())


def membership(raw, target=None):
    """Return the literal occurrences in an explicit course/option list and reasons to withhold."""
    inline = list(OPEN_EXTRA.finditer(raw))
    # Mask the inline exception but retain its association with the prior adjacent mention.
    prefix = OPEN_EXTRA.sub(mask,raw)
    cut = NOTES.search(prefix)
    head = prefix[:cut.start()] if cut else prefix
    tail = raw[len(head):]
    candidates = list(CODE.finditer(head))
    if not candidates:
        return {}, "no_named_antecedent_in_checked_clause"
    if TIMING.search(head):
        return {}, "negation_recommendation_or_timing_needs_clause_review"
    stripped = CODE.sub(mask,head)
    # The saved text has an incomplete token in these otherwise explicit lists.
    # The token never becomes an edge, and the exact known course mentions remain in scope.
    if target=="MAT309H1":
        stripped = re.sub(r"\bMAT1581(?=\s*,)",mask,stripped)
    if target=="ECO227Y1":
        stripped = re.sub(r"\bMAT(?=\s*\(55%\))",mask,stripped)
    stripped = AFTER_LEVEL.sub(mask,stripped)
    for pattern in QUALIFIERS:
        stripped = re.sub(pattern,mask,stripped,flags=re.I)
    stripped = re.sub(r"\b(?:and|or|a)\b|[\u200b\s,;:.()\[\]/+*&-]+","",stripped,flags=re.I)
    if stripped:
        return {}, "unsupported_remaining_prose"

    found = {}
    for m in candidates:
        code = m.group()
        qualifiers = [x for x in inline if x["code"]==code]
        # A distant recommendation can coexist with an independent valid earlier branch.
        if any(x.start()>=m.end() and not raw[m.end():x.start()].strip() for x in qualifiers
               if re.search(r"concurrent|co-requisite",x.group(),re.I)):
            continue
        if re.search(r"\b(?:co-?requisites?|concurrent\w*|not accepted|excluded)\b",tail,re.I) and code in CODE.findall(tail):
            continue
        if re.search(r"\b(?:prerequisites? (?:may be|are) waived|can also be taken concurrently)\b",tail,re.I):
            continue
        found.setdefault(code,dict(start=m.start(),end=m.end(),literal=code,role="possible_membership_only",
                                   clause_contains_pool=bool(re.search(POOL,head,re.I))))
    return found, "no_verified_occurrence_after_scope_check"


def review():
    """Apply membership-only rules and trace every pending pair to its original disposition."""
    courses = {x["code"]:x for x in read_json(OUT/"courses.json")}
    with (DEST/"all_internal_pairs.csv").open(newline="") as f:
        baseline = list(csv.DictReader(f))
    mentions = defaultdict(list)
    for item in read_json(OUT/"reference_occurrences.json"):
        if item["scope"]=="inside_artsci" and item["field"]=="prereq":
            mentions[item["source"],item["target"]].append(item)
    evaluated = {}
    prior_edges, decisions, final_rows, newly = [], [], [], []
    for row in baseline:
        source,target = row["source"],row["target"]
        outcome = row["classification"]
        row["possible"] = row["possible"]=="True"
        if outcome=="unconfirmed":
            raw = courses[target]["prereq"]
            if target not in evaluated:
                evaluated[target] = membership(raw,target)
            approved,reason = evaluated[target]
            evidence = approved.get(source)
            records = mentions[source,target]
            if row["reason"]=="also_listed_as_corequisite":
                evidence,reason = None,"explicit_prerequisite_corequisite_conflict"
            if source==target:
                evidence,reason = None,"self_mention_only_or_invalid_precedence"
            if evidence and not any(
                r["start"]==evidence["start"] and r["role"] not in {
                    "recommended_inline","recommended","concurrent_or_prior","excluded_from_pool",
                    "historical_alias","substitution_target"}
                for r in records
            ):
                evidence,reason = None,"known_non_prerequisite_occurrence"
            explicitly_rejected = (
                not evidence and re.search(rf"\b{re.escape(source)}\s+is not accepted preparation\b",raw,re.I)
            )
            if explicitly_rejected:
                row["classification"] = "explicitly_not_accepted"
                reason = "official_clause_excludes_course"
            if evidence:
                assert raw[evidence["start"]:evidence["end"]]==source
                row.update(possible=True,classification=evidence["role"],tags="membership_confirmed_grouping_unverified",
                           certificate="independent_course_list_membership")
                newly.append(dict(source=source,target=target,clause=evidence,url=row["url"],prerequisite=raw))
            decisions.append(dict(source=source,target=target,prior_reason=row["reason"],
                                  decision="accepted" if evidence else "excluded" if explicitly_rejected else "pending",
                                  reason="" if evidence else reason,
                                  evidence=evidence,url=row["url"],prerequisite=raw))
        elif row["possible"]:
            prior_edges.append((source,target))
        final_rows.append(row)
    OUTPUT.mkdir(exist_ok=True)
    fields = ("source","target","prior_reason","decision","reason","url","prerequisite")
    write_csv(OUTPUT/"review_of_2502_pairs.csv",decisions,fields)
    write_json(OUTPUT/"new_edge_evidence.json",newly)
    write_csv(OUTPUT/"still_unconfirmed.csv",[x for x in decisions if x["decision"]=="pending"],fields)
    write_json(OUTPUT/"verification_summary.json",dict(
        pairs_reviewed=len(decisions),accepted=len(newly),excluded=sum(x["decision"]=="excluded" for x in decisions),remaining=sum(x["decision"]=="pending" for x in decisions),
        by_prior_reason=[dict(reason=k,status=s,pairs=n) for (k,s),n in sorted(
            Counter((z["prior_reason"],z["decision"]) for z in decisions).items())],
        remaining_by_reason=dict(Counter(z["reason"] for z in decisions if z["decision"]=="pending")),
        input_sha256={str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in (MANIFEST,DEST/"all_internal_pairs.csv",OUT/"courses.json",OUT/"reference_occurrences.json")},
        structure=make_network(final_rows,courses,"possible",OUTPUT)
    ))
    assert len(newly)+len(prior_edges)==sum(x["possible"] for x in final_rows)


if __name__=="__main__":
    review()

