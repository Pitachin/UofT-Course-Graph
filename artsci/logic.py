"""Validate explicit prerequisite logic against the current catalogue text."""
import re
from collections import defaultdict
from catalogue import CODE

# Calendar conventions: ordinary lists of requirements contain alternatives separated by /.
# Explicit + binds paired courses within one option.
TOK = re.compile(rf"(?P<course>{CODE.pattern})|(?P<grade>\(\s*(\d{{1,3}})\s*%\s*\))|"
                 r"(?P<all>[,;]|\band\b)|(?P<any>/|\bor\b)|(?P<pair>\+)|"
                 r"(?P<open>[\[(])|(?P<close>[\])])|(?P<space>[\s\u200b]+)|(?P<other>.)",re.I)
FEATURES = {
    "permission":r"\b(permission|consent|approval|discretion)\b",
    "credit":r"\bcredits?\b","program":r"\b(program(me)?|specialist|major|minor|enrolment|enrollment)\b",
    "grade":r"%|\b(mark|grade|GPA)\b","recommendation":r"\b(recommended|recommendation|advised)\b",
    "concurrent":r"\b(concurrent\w*|corequisite|co-requisite)\b",
    "equivalent":r"\bequivalent\b","credit_pool":r"\b(?:credits? (?:in|from)|(?:one|two|three) of (?:the )?following)\b"}


def formula(raw: str | None):
    """Parse a complete, explicit course-only expression. Reject unmatched text or grouping."""
    if not raw:
        return None
    tokens=[(m.lastgroup,m.group(),m.span()) for m in TOK.finditer(raw.rstrip().rstrip(".")) if m.lastgroup!="space"]
    if not tokens or any(k=="other" for k,_,_ in tokens):
        return None
    pos=0
    def atom():
        nonlocal pos
        kind,value,span=tokens[pos]
        pos+=1
        if kind=="open":
            node=series()
            if tokens[pos][1]!={"(":")","[":"]"}[value]:
                raise ValueError
            pos+=1
            return node
        if kind!="course":
            raise ValueError
        node=dict(type="course",code=value.upper(),code_span=list(span))
        if pos<len(tokens) and tokens[pos][0]=="grade":
            node["minimum_grade"]=dict(percent=int(re.search(r"\d+",tokens[pos][1])[0]))
            pos+=1
        return node
    def join(parse,operator,name):
        nonlocal pos
        nodes=[parse()]
        while pos<len(tokens) and tokens[pos][0]==operator:
            pos+=1
            nodes.append(parse())
        return nodes[0] if len(nodes)==1 else dict(type=name,children=nodes)
    def pair():
        return join(atom,"pair","all")
    def options():
        return join(pair,"any","any")
    def series():
        return join(options,"all","all")
    try:
        tree=series()
        return tree if pos==len(tokens) else None
    except (ValueError,IndexError):
        return None


def validate_tree(node, raw):
    """Repair leaves consisting solely of an explicit expression, checking source spans."""
    if isinstance(node,list):
        return [validate_tree(v,raw) for v in node]
    if not isinstance(node,dict):
        return node
    if node.get("type")=="unresolved" and "span" in node:
        a,b=node["span"]
        snippet=raw[a:b]
        found=formula(snippet)
        if found:
            def offset(x):
                if "code_span" in x:
                    x["code_span"]=[k+a for k in x["code_span"]]
                for child in x.get("children",[]):
                    offset(child)
            offset(found)
            return found
    if node.get("type")=="course":
        a,b=node["code_span"]
        if raw[a:b].replace(" ","").upper()!=node["code"]:
            return dict(type="unresolved",span=node["span"],reason="literal_span_mismatch")
    return {k:validate_tree(v,raw) for k,v in node.items()}


def leaves(node, path=()):
    """Yield eligible course clauses with logical ancestry, excluding notes and conditions."""
    if not node:
        return
    kind=node["type"]
    here=(*path,kind)
    if kind=="course":
        yield node,here
    elif kind in {"all","any","at_least"}:
        for child in node["children"]:
            yield from leaves(child,here)
    elif kind=="cases":
        yield from leaves(node.get("default"),here)
        for branch in node["branches"]:
            yield from leaves(branch,here)
    elif kind=="case":
        yield from leaves(node.get("expression"),here)
    elif kind=="credit_from":
        yield from leaves(node["pool"],here)
    elif kind=="minimum_grade":
        yield from leaves(node["requirement"],here)
    # Timing nodes permit concurrency and cannot establish a strict prerequisite.


def explicit_credit_pool(raw):
    """Decode a closed list after an explicit numeric credit-pool directive."""
    pattern = (r"(?P<total>\d+(?:\.\d+)?) credits? and "
               r"(?P<pool>\d+(?:\.\d+)?) credits? from the following:\s*")
    lead = re.match(pattern,raw,re.I)
    if not lead:
        return None
    remainder = raw[lead.end():].rstrip(". ")
    options = []
    offset = lead.end()
    for item in remainder.split(","):
        option = re.fullmatch(rf"\s*(?P<code>{CODE.pattern})(?:\s+(?P<mark>\d))?\s*",item)
        if not option:
            return None
        start,end = option.span("code")
        options.append(dict(type="course",code=option["code"],code_span=[offset+start,offset+end],
                            printed_marker=option["mark"]))
        offset += len(item) + 1
    return dict(type="all",children=[
        dict(type="condition",kind="completed_credits",credits=lead["total"]),
        dict(type="credit_from",credits=lead["pool"],pool=dict(type="any",children=options))
    ])


def inline_non_prerequisites(raw):
    """Recognize directly scoped recommended or concurrently permitted occurrences."""
    roles = {}
    for match in CODE.finditer(raw):
        tail = raw[match.end():]
        code = re.escape(match.group())
        timing = r"(?:may be taken as a co-?requisite|can be taken concurrently)"
        adjacent = rf"^\s*\(\s*(?:note:\s*)?{code}\s+{timing}"
        if re.search(adjacent,tail,re.I) or re.match(rf"\s+{timing}",tail,re.I):
            roles[str(match.start())] = "concurrent_or_prior"
        if re.match(r"\s*(?:\(recommended\)|recommended\))",tail,re.I):
            roles[str(match.start())] = "recommended_inline"
    return roles


def interpret(row, baseline):
    """Keep the full expression and record the provenance of every usable course clause."""
    raw=row["prereq"] or ""
    tree=formula(raw)
    pool_tree=explicit_credit_pool(raw)
    prior=baseline.get("requirements",{}).get("prereq",{}) if raw and baseline.get("prereq")==raw else {}
    rules=prior.get("rules",[])
    if tree:
        method="independent_calendar_grammar"
    elif pool_tree:
        tree=pool_tree
        method="explicit_credit_pool"
    elif raw.casefold().strip() in {"none","n/a"}:
        method="explicit_none"
    elif prior:
        tree=validate_tree(prior.get("expression"),raw)
        method="text_matched_structured_snapshot"
    else:
        method="unparsed" if raw else "absent"
    features=[name for name,pattern in FEATURES.items() if re.search(pattern,raw,re.I)]
    clauses=defaultdict(list)
    blocked=defaultdict(set)
    for ref in prior.get("references",[]):
        if ref["role"] in {"recommended","excluded_from_pool","historical_alias","substitution_target"}:
            blocked[ref["code"]].add(tuple(ref["span"]))
    # An explicit pool can have stray commas or footnote numbers in the inherited tree.
    pool=re.search(r"\b(?:credits? from (?:the following|among)|(?:one|two|three) of the following)\s*:\s*",raw,re.I)
    for leaf,path in leaves(tree):
        code=leaf["code"]
        a,b=leaf["code_span"]
        if raw[a:b].upper()!=code or (a,b) in blocked[code]:
            continue
        if pool and a>=pool.end() and not re.search(r"[.;]",raw[pool.end():a]):
            role="credit_pool_option"
        elif any(k in path for k in ("at_least","credit_from")):
            role="credit_pool_option"
        elif "cases" in path:
            role="conditional"
        elif "any" in path:
            role="option"
        elif method=="independent_calendar_grammar":
            role="mandatory"
        elif prior.get("status")=="parsed" and not rules and not set(features)&{"credit_pool","recommendation","concurrent","equivalent"}:
            role="required_in_parsed_clause"
        else:
            role="partial_clause"
        clauses[code].append(dict(role=role,span=[a,b],path=list(path),minimum_grade=leaf.get("minimum_grade")))
    for ref in prior.get("references",[]):
        if ref["role"]=="substitute" and raw[slice(*ref["span"])].upper()==ref["code"]:
            clauses[ref["code"]].append(dict(role="conditional_substitution",span=ref["span"],path=["rules","substitution"]))
    return dict(method=method,expression=tree,features=features,rules=rules,
                notes=prior.get("notes",[]),recommendations=prior.get("recommendations",[]),
                inherited_status=prior.get("status"),inherited_issues=prior.get("issues",[]),
                inline_non_prerequisites=inline_non_prerequisites(raw)),dict(clauses)

