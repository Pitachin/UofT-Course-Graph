"""Audit the search-page inventory against independent program-area course listings."""
import re
from collections import Counter, defaultdict
from urllib.parse import urljoin

from sources import AREAS, BASE, HERE, SEARCH, SAMPLES, page_index, section_urls, read_json, write_json

FIELDS = {"prereq":"prerequisite","corequisite":"corequisite","exclusion":"exclusion",
          "recommended":"recommended","previous":"previous-course-number","breadth":"breadth-requirements"}
CODE = re.compile(r"\b(?:[A-Z]{3,4}\d{2,4}[HY](?:[0135])?|KPE433H|ARC2016|ARC3300|RSM2026)\b")
TITLE = re.compile(r"^([A-Za-z0-9]+)\s+[-–—•]\s+(.+)$")


def text(tag):
    """Reproduce the prior scraper's exact text normalization for span comparisons."""
    return tag.get_text(" ",strip=True) if tag else None


def comparable(value):
    """Normalize space and zero-width separators only for source comparison."""
    return " ".join((value or "").replace("\u200b","").split())


def field_values(tag, detail=False):
    """Preserve all labelled values and the code-to-URL links within each field."""
    values,links = {},{}
    for key,slug in FIELDS.items():
        selector = f".field--name-field-{slug} .field__item" if detail else f".views-field-field-{slug} .field-content"
        tags=tag.select(selector)
        values[key]=" ".join(text(t) for t in tags) if tags else None
        links[key]=[{"literal":text(a),"url":urljoin(BASE,a["href"])} for t in tags for a in t.select("a[href]")]
    return values,links


def heading(header):
    """Cross-check accessible and visible headings and keep disagreements for review."""
    inner=header.select_one("[aria-label]")
    visible=text(header)
    label=inner["aria-label"] if inner else visible
    match=TITLE.fullmatch(visible) or TITLE.fullmatch(label)
    if not match:
        raise ValueError(f"Unexpected course heading {label!r}")
    return match[1],match[2],comparable(visible)!=comparable(label)


def inventory(ev):
    """Verify pagination, compare every saved row and independently locate each program area."""
    first=ev.get(SEARCH)
    last=page_index(first.select_one('a[title="Go to last page"]'))
    data, pages, anomalies, duplicates = {},[],[],[]
    for i in range(last+1):
        url=f"{SEARCH}?page={i}"
        page=ev.get(url)
        current=page.select_one('.pager [aria-current="page"]')
        assert current and page_index(current)==i,(i,"active page")
        nxt=page.select_one('.pager__item--next a')
        assert (page_index(nxt) if nxt else None)==(i+1 if i<last else None),(i,"next link")
        rows=page.select(".view-content > .views-row")
        headers=page.select(".js-views-accordion-group-header")
        assert len(rows)==len(headers)>0,(i,"row/header mismatch")
        codes=[]
        for item in rows:
            code,title,mismatch=heading(item.select_one(".js-views-accordion-group-header"))
            values,links=field_values(item)
            row=dict(code=code,title=title,page=url,course_url=BASE+"/course/"+code.lower(),**values,links=links)
            if mismatch:
                anomalies.append([code,"visible_heading_differs",url])
            if code in data:
                duplicates.append([code,data[code]["page"],url])
                if any(data[code][k]!=row[k] for k in ["title",*FIELDS]):
                    raise ValueError(f"Conflicting duplicate {code}")
            data[code]=row
            codes.append(code)
            for tag in item.select(".views-field"):
                label=tag.select_one(".views-label")
                if label and not tag.select_one(".field-content"):
                    anomalies.append([code,"label_without_content:"+text(label),url])
            for k,v in values.items():
                if v=="" or (v and re.search(r"(?:…|\.\.\.)\s*$",v)):
                    anomalies.append([code,"empty_or_ellipsis:"+k,url])
        pages.append(dict(page=i,url=url,rows=len(codes),first=codes[0],last=codes[-1]))
    assert [heading(h)[0] for h in first.select(".js-views-accordion-group-header")]==list(data)[:pages[0]["rows"]]
    sections=defaultdict(list)
    sections_diff=[]
    section_counts=[]
    orphan={}
    for url in section_urls(ev.get(AREAS)):
        sec=ev.get(url)
        name=text(sec.select_one("h1.page-title"))
        if not name:
            raise ValueError(f"Section missing title: {url}")
        intro=sec.select_one(".views-field-body")
        body=comparable(text(intro))
        department="Department of "+name
        # Only annotate an eponymous department explicitly named in the section introduction.
        matched=re.search(r"\b"+re.escape(department)+r"\b",body,re.I)
        cards=[h for h in sec.select(".js-views-accordion-group-header")
               if re.match(r"^[A-Z]{2,5}\d",text(h))]
        section_counts.append(dict(section=name,url=url,course_headings=len(cards)))
        for h in cards:
            c,t,mis=heading(h)
            units=dict(area=name,url=url,department=department if matched else None)
            if units not in sections[c]:
                sections[c].append(units)
            vals,links=field_values(h.find_next_sibling())
            if c not in data:
                orphan[c]=dict(code=c,title=t,page=url,course_url=BASE+"/course/"+c.lower(),**vals,links=links)
                continue
            for field,value in dict(title=t,**vals).items():
                if comparable(value)!=comparable(data[c][field]):
                    sections_diff.append(dict(code=c,field=field,section=url,section_value=value,
                                              listing_value=data[c][field]))
    for c,row in orphan.items():
        data[c]=row
    for c,row in data.items():
        row["academic_units"]=sections[c]
    oldrows=read_json(HERE.parent/"data/raw/art&sci_raw.json")
    old={r["code"]:r for r in oldrows}
    changes=[]
    for c in sorted(old.keys()|data.keys()):
        if c not in old or c not in data:
            changes.append(dict(code=c,field="membership",old=c in old,new=c in data))
        else:
            for field in ("title","prereq","corequisite","exclusion","breadth"):
                before=old[c]["name" if field=="title" else field]
                after=data[c][field]
                if before!=after:
                    changes.append(dict(code=c,field=field,old=before,new=after))
    return data, dict(pages=pages,old_rows=len(oldrows),old_duplicate_codes={c:n for c,n in Counter(r["code"] for r in oldrows).items() if n>1},
        changes=changes,duplicates=duplicates,html_flags=anomalies,section_inventory=section_counts,
        section_only=sorted(orphan),search_only=sorted(set(data)-{c for c,v in sections.items() if v}),
        section_differences=sections_diff)

