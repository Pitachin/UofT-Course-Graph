"""Certify explicit enrolment paths using closed forms in the Calendar."""
import re
from collections import defaultdict
from decimal import Decimal

from catalogue import CODE
from logic import formula


def leaf(code):
    """Represent an exact course identifier."""
    return {"type":"course","code":code}


def join(kind, nodes):
    """Keep the operators of a conjunction or disjunction."""
    return nodes[0] if len(nodes)==1 else {"type":kind,"children":nodes}


def flat_pool(raw):
    """Read only an exhaustive pool of individual courses with a numeric threshold."""
    match = re.fullmatch(
        r"(?:(?P<total>\d+(?:\.\d+)?) credits? and\s+)?"
        r"(?P<need>\d+(?:\.\d+)?) credits? (?:from|among)(?: the following)?\s*:?\s*(?P<pool>.+)",
        raw,re.I
    )
    if not match:
        return None
    options = {}
    for token in re.split(r"\s*(?:[,/]|\band\b|\bor\b)\s*",match["pool"]):
        # A trailing printed footnote digit is handled only in the explicitly checked History case.
        if not CODE.fullmatch(token):
            return None
        unit = re.search(r"([HY])[0135]?$",token)
        if not unit or token in options:
            return None
        options[token] = "0.5" if unit[1]=="H" else "1"
    need = Decimal(match["need"])
    if not Decimal(0)<need<=sum(map(Decimal,options.values())):
        return None
    pool = {"type":"flat_credit_pool","credits":str(need),"options":options}
    if match["total"]:
        return join("all",[{"type":"condition","kind":"credit","text":match["total"]+" credits"},pool])
    return pool


GRADE = r"\d{1,3}\s*%"
GRADE_PREFIX = rf"(?:(?:a )?minimum(?: grade| mark)?(?: of)?\s+)?({GRADE})(?:\s+or higher)?\s+in\s+"
GRADE_SUFFIX = rf"(?:\(\s*(?:minimum\s+)?({GRADE})(?:\s+(?:minimum|or higher(?: grade)?))?\s*\)|\s+with a minimum grade of\s+({GRADE}))"
NON_COURSE = (
    ("permission", r"(?:with |by )?(?:the )?(?:permission|consent|approval) (?:from|of) (?:the )?(?:instructor|department|chair|academic unit|course coordinator)(?: and (?:the )?department)?(?: \(by ballot\))?"),
    ("credit", r"(?:at least )?(?:completion of )?\d+(?:\.\d+)? credits?(?: in [A-Z]{3}(?:/[A-Z]{3})?)?(?: at the \d{3}\+? level(?: in [A-Z]{3}(?:/[A-Z]{3})?)?)?"),
    ("equivalent",r"(?:(?:their|other) )?equivalent(?: (?:preparation|programming experience|background))?"),
)


def ambiguous_operators(raw):
    """Reject mixed English conjunction/disjunction at the same ungrouped depth."""
    def mixed(values):
        return "or" in values and bool(values & {"and",",",";"})

    marks = defaultdict(set)
    depth = 0
    for token in re.findall(r"[()\[\],;/+]|\b(?:and|or)\b",raw,re.I):
        if token in "([":
            depth += 1
        elif token in ")]":
            if mixed(marks.pop(depth,set())):
                return True
            depth -= 1
        elif token.lower() in {"and","or",",",";"}:
            marks[depth].add(token.lower())
    return any(mixed(values) for values in marks.values())


NUMBER = {"one":1,"two":2,"three":3,"1":1,"2":2,"3":3}


def labelled_count(raw):
    """Parse a closed list of single courses with a stated minimum count."""
    match = re.fullmatch(
        r"(?:(?P<other>.+?)\s*,\s*and\s+)?(?:at least )?"
        r"(?P<n>one|two|three|[123])(?: courses?)? (?:of|from)"
        r"(?: the following)?\s*:?\s*(?P<choices>.+)",raw,re.I
    )
    if not match:
        return None
    tokens = re.split(r"\s*(?:,\s*(?:or\s+)?|/|\bor\b)\s*",match["choices"])
    need = NUMBER[match["n"].lower()]
    if not all(CODE.fullmatch(token) for token in tokens) or len(set(tokens))!=len(tokens) or need>len(tokens):
        return None
    group = {"type":"choice_count","count":need,"choices":tokens}
    if not match["other"]:
        return group
    other = parse(match["other"])
    return join("all",[other,group]) if other else None


def documented_tail(raw):
    """Handle two narrowly supported notes without promoting codes mentioned only in them."""
    split = re.fullmatch(r"(.+?)\s*\.\s+(Further prerequisites .*may be required.*)",raw,re.I)
    if split:
        main = parse(split[1])
        return join("all",[main,{"type":"condition","kind":"additional_conditions","text":split[2]}]) if main else None
    split = re.fullmatch(r"(.+?)\s*\.\s+((?:Students|Life sciences students) who do not have all of the "
                         r"required prerequisites are encouraged to contact .+? to seek a waiver)",raw,re.I)
    if split:
        main = parse(split[1])
        return {"type":"published_route_with_waiver_review","children":[main],"text":split[2]} if main else None
    return None


def parse(raw):
    """Parse a complete restricted expression independently of the old structured snapshot."""
    raw = raw.strip().rstrip(".").replace("\u200b","")
    if not raw:
        return None
    known = flat_pool(raw) or labelled_count(raw) or documented_tail(raw)
    if known:
        return known
    if re.search(r"\b(?:and/or|recommended|previously|formerly)\b",raw,re.I):
        return None
    placeholders = {}
    if re.search(r"\bZZZ\d{3}H1\b",raw):
        return None

    def put(node):
        ident = f"ZZZ{len(placeholders):03d}H1"
        placeholders[ident] = node
        return ident

    def with_grade(code, value):
        return put(dict(leaf(code),minimum_grade={"percent":int(value.replace("%","").strip())}))

    credit = re.fullmatch(r"((?:completion of )?\d+(?:\.\d+)? credits?)\s*,?\s+including\s+(.+)",raw,re.I)
    if credit:
        included = parse(credit[2])
        if included:
            return join("all",[{"type":"condition","kind":"credit","text":credit[1]},included])
    source = raw
    raw = re.sub(rf"{GRADE_PREFIX}(?P<code>{CODE.pattern})",
                 lambda m: with_grade(m["code"],m[1]),raw,flags=re.I)
    raw = re.sub(rf"(?P<code>{CODE.pattern})\s*{GRADE_SUFFIX}",
                 lambda m: with_grade(m["code"],m[2] or m[3]),raw,flags=re.I)
    raw = re.sub(r"^successful completion of\s+", "", raw, flags=re.I)
    for kind, pattern in NON_COURSE:
        raw = re.sub(pattern,lambda m:put({"type":"condition","kind":kind,"text":m.group()}),raw,flags=re.I)
    ambiguous = ambiguous_operators(raw)
    # Phrases recognized by exception must leave no unexplained operators or words.
    raw = re.sub(r"([,;])\s*and\s+",r"\1",raw,flags=re.I)
    tree = formula(raw)
    if not tree:
        return None

    def restore(node):
        if node["type"]=="course":
            code = node["code"]
            if code in placeholders:
                return placeholders[code]
            return {key:value for key,value in node.items() if key!="code_span"}
        return join(node["type"],[restore(child) for child in node["children"]])

    if "/" in source and re.search(rf"{GRADE_PREFIX}{CODE.pattern}\s*/\s*{CODE.pattern}",source,re.I):
        # The threshold may govern multiple alternatives unless each has its own threshold.
        return None
    restored = restore(tree)
    if ambiguous:
        roles,_ = classify_paths(restored)
        return {"type":"ambiguously_grouped","courses":sorted(roles),"text":source}
    return restored


COHORT = re.compile(r"(?:Prerequisite\s+)?for\s+([^:.;]{2,100}?)(?:\s+students?)?\s*:",re.I)


def by_cohort(raw):
    """Parse explicit cohort scopes with a complete formula in each published branch."""
    headers = list(COHORT.finditer(raw))
    if not headers:
        return None
    default_text = raw[:headers[0].start()].strip(" .;")
    default = parse(default_text)
    if (default_text and not default) or (not default_text and len(headers)<2):
        return None
    branches = []
    for i,m in enumerate(headers):
        end = headers[i+1].start() if i+1<len(headers) else len(raw)
        value = parse(raw[m.end():end].strip(" .;"))
        if not value:
            return None
        branches.append({"label":m[1],"expression":value})
    return {"type":"cases","default":default,"branches":branches}


def classify_paths(tree, context=()):
    """Return possible tags and indispensable named courses before campus filtering."""
    kind = tree["type"]
    tags = defaultdict(set)
    if kind=="condition":
        return tags,set()
    if kind=="course":
        tags[tree["code"]].update(context or ("required_candidate",))
        return tags,{tree["code"]}
    if kind=="ambiguously_grouped":
        for code in tree["courses"]:
            tags[code].update((*context,"alternative","grouping_unconfirmed"))
        return tags,set()
    if kind=="choice_count":
        choices = tree["choices"]
        for code in choices:
            tags[code].update((*context,"credit_pool_member"))
        return tags,set(choices) if len(choices)==tree["count"] else set()
    if kind=="flat_credit_pool":
        values = {key:Decimal(value) for key,value in tree["options"].items()}
        need = Decimal(tree["credits"])
        total = sum(values.values())
        for code in values:
            tags[code].update((*context,"credit_pool_member"))
        return tags,{code for code,value in values.items() if total-value<need}
    children = tree.get("children",[])
    if kind=="any":
        context = (*context,"alternative")
    if kind=="published_route_with_waiver_review":
        context = (*context,"conditional")
    if kind=="cases":
        context = (*context,"conditional")
        children = [branch["expression"] for branch in tree["branches"]]
        if tree.get("default"):
            children.insert(0,tree["default"])
    must = []
    for child in children:
        found,required = classify_paths(child,context)
        for code,kinds in found.items():
            tags[code].update(kinds)
        must.append(required)
    if kind=="all":
        return tags,set.union(set(),*must)
    if not must or kind=="published_route_with_waiver_review" or (kind=="cases" and not tree["default"]):
        return tags,set()
    return tags,set.intersection(*must)


def issue_family(raw, mentions):
    """Give reviewable reasons for unresolved uses without inventing relationships."""
    expression = raw.lower()
    if any(m["role"] in {"recommended","recommended_inline","concurrent_or_prior",
                        "historical_alias","excluded_from_pool","substitution_target"} for m in mentions):
        return "disqualified_or_reclassified_context"
    if any(m["source"]==m["target"] for m in mentions):
        return "self_mention_in_prose"
    checks = {
        "recommendation_timing_or_negation":r"recommend|concurrent|co-?requisite|not accepted|not required|exclu",
        "cohort_program_or_substitution":r"for .*students:|enrol|specialist|major|program|substitut|in place of",
        "credit_pool_or_open_course_list":r"credit|one of|two of|of the following|level|a course in",
        "grade_or_grade_scope":r"%|minimum mark|minimum grade|average",
        "permission_waiver_or_equivalence":r"permission|consent|waiver|equivalent|placement|approval",
        "grouping_or_punctuation":r"[/()\[\]]|\band\b|\bor\b",
    }
    return next((label for label,p in checks.items() if re.search(p,expression)),"unsupported_prose_or_annotation")

