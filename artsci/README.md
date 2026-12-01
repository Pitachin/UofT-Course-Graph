# Arts & Science Course Data Audit

Before I could build a course network, I wanted to make sure I had the right courses and that I was reading the prerequisites correctly. This is the first audit of U of T’s 2026–27 Faculty of Arts & Science calendar. I compared my original scrape with the official pages saved on November 30, 2026, Toronto time. Each current course code gets one node, and arrows go from prerequisite to postrequisite. The counts are for courses listed in the calendar. Term-by-term offerings are a separate question. [Course Search](https://artsci.calendar.utoronto.ca/search-courses) · [Program Areas A–Z](https://artsci.calendar.utoronto.ca/listing-program-subject-areas)

The numbers here are from the first pass. For the follow-up, see [Possible and Mandatory network validation](NETWORK_VALIDATION.md), the [updated Possible network and paper replication](POSSIBLE_RESEARCH.md), and the [Science course study](science/README.md).

## Did the scraper get every page?

- The search ran from page 0 to 178. The first 178 pages had 30 courses each, and the last had 28. Both snapshots had **5,368 rows and 5,368 unique course codes**. Titles, prerequisites, corequisites, exclusions, and breadth requirements matched row by row. There were zero duplicates, additions, or removals. Every code followed the A&S H1/Y1 or H0/Y0 format, including 168 codes ending in 0. [Pagination and field checks](output/catalogue_inventory.json)
- The 86 program-area pages had 5,867 course listings for 5,346 distinct codes. The other 22 courses were in search, and I checked all 22 on their own course pages. Across 31 detail pages checked, the titles, prerequisites, corequisites, and exclusions matched. ECO220Y1 had the only automated mismatch. Its two breadth requirements were separated by a comma on the search card and listed separately on the course page. [Course page checks](output/detail_checks.json)
- My first scraper found the last page by pulling every digit out of the pager link. This pass also checks the next link, empty pages, and row counts. I switched to the visible course title after finding 514 places where the `aria-label` differed. For example, ABP103Y1’s label kept only the part of the title after the colon. The 5,368 visible titles matched the original scrape. FOR410H1 had an empty recommended-preparation label in both views. I also picked up 1,196 recommended-preparation fields and 846 previous course-number fields that the first scrape hadn’t saved. [Original scraper](../scraper/scraper.py) · [HTML anomalies](output/catalogue_inventory.json)

## What counts as an A&S course?

I used current A&S calendar membership. A course offered only by another faculty or campus stays in the data as an external reference when another course lists it. I found 43 A&S codes in other saved calendars, including 29 in Engineering, 12 in Music, and 3 in Daniels, with some overlap. A shared listing records where the course appears. I kept previous course numbers as historical references, including cases where one old code points to several current courses. Exclusions are recorded separately from previous-number mappings. [Cleaned course records](output/courses.json) · [Historical course numbers](output/historical_numbers.json)

For subject counts I used the code prefix. There are 91 MAT, 82 CSC, 51 STA, 115 ECO, 9 BIO, and 62 CHM courses. The course records also keep all listed program areas. I recorded possible departments only where a program-area page or the U of T academic unit directory supplied evidence. **2,633 courses had no confirmed department evidence and 17 had more than one candidate.** There were 1,323 internal edges where both courses had known department candidates and the two sets did not overlap. [All subject counts](output/subject_counts.csv) · [U of T academic unit directory](https://www.vpacademic.utoronto.ca/academic-units/academic-unit-list-departments-edus/)

## How I checked the prerequisites

| First-pass count | Total |
|---|---:|
| Courses with text in the prerequisite field | 3,810 |
| Courses with a published requirement, after excluding one field that says `None` | 3,809 |
| Courses with at least one internal prerequisite edge | 2,213 |
| Courses with text in the corequisite field | 212 |
| Courses with text in the exclusion field | 1,848 |
| Directed edges in the internal graph | 7,115 |
| Isolated courses | 2,613 |
| Course pairs where the prerequisite field mentions the course itself | 15 |
| Verified self-loops | 0 |
| Multi-course strongly connected components with a cycle | 1 |

I followed the calendar’s rules for commas, semicolons, slashes, brackets, and plus signs. In this pass, 1,227 courses were parsed independently, 2,581 reused a structured record with exactly matching source text, and one explicit credit pool was parsed separately. I checked the original position of each course code that made it into the graph. The structured records keep AND and OR groups, grade thresholds, credit requirements, program restrictions, and permission clauses. For the eight pairs that appear under both prerequisites and corequisites, I saved both fields for review. Requirements that explicitly allow concurrent enrolment are marked as such. An ordinary edge needs an explicit course prerequisite. Recommendations, corequisites, exclusions, and standalone permission, credit, or program requirements are recorded separately. [Calendar notation](https://artsci.calendar.utoronto.ca/how-use-calendar) · [Enrolment policy](https://artsci.calendar.utoronto.ca/course-enrolment) · [Overlapping fields](output/prerequisite_corequisite_collisions.csv)

The first-pass graph had **7,115 edges**. Those edges include verified alternatives, credit-pool options, conditional substitutions, and course codes corroborated in partly parsed text. A course can have an edge because it is one option in a larger requirement. The original text and the edge type stay in the audit. I left 1,006 internal pairs marked for review. Another 1,369 prerequisite fields had text but yielded no usable explicit course code, including standalone credit or permission requirements, background knowledge, and the field that says `None`. The arrow direction and single-edge representation follow Section II of the Caltech paper. [Paper](https://arxiv.org/abs/2210.01269v3) · [Authors’ data and code](https://github.com/pstavrin/Course-Prerequisite-Networks) · [Every reference and its type](output/reference_occurrences.json) · [Fields marked for review](output/prerequisite_review.json)

| Where the prerequisite points | Distinct pairs mentioned | Verified options or requirements |
|---|---:|---:|
| Within A&S | 8,116 | 7,115 |
| UTM or UTSC | 1,827 | 1,401 |
| Other faculty, same or unconfirmed campus | 185 | 182 |
| Old code with one current mapping | 257 | 239 |
| Old code shared by or split across current courses | 355 | 324 |
| Official page says the course is outside the current calendar | 216 | 190 |
| Official page returns 404 | 14 | 14 |
| Incomplete course code | 16 | 0 |
| Other unmatched full code | 1 | 0 |

There were 859 historical or unmatched pairs. I opened the official links for 97 distinct A&S codes missing from course search. Of those, 87 led to a notice that the course was outside the current calendar and 10 returned 404. A missing listing leaves open whether the course was retired, renumbered, or moved to another faculty. External matches came from saved snapshots or links in the official text. [External and unmatched references](output/prerequisite_reference_review.csv) · [Checks for all 97 codes](output/unlisted_course_checks.json)

One cycle stood out. HIS481H1 is an option for HIS394H1, which also has an instructor-permission route. HIS394H1 can count toward the one-credit requirement for HIS481H1. Both links show up in the official course descriptions, so both stay in the Possible graph. [HIS394H1](https://artsci.calendar.utoronto.ca/course/his394h1) · [HIS481H1](https://artsci.calendar.utoronto.ca/course/his481h1) · [Cycle evidence](output/cycles.json) · [Self-mentions in context](output/self_references.json)

## A few courses I spot-checked

| Course | What the calendar says |
|---|---|
| [MAT237Y1](https://artsci.calendar.utoronto.ca/course/mat237y1) | You need a calculus path and a linear algebra path. Some calculus options are combinations of courses inside brackets. |
| [CSC311H1](https://artsci.calendar.utoronto.ca/course/csc311h1) | A&S students and Engineering students have separate paths. The percentages are kept in the text and harder cases are flagged. Recommended preparation and exclusions each have their own field. |
| [STA302H1](https://artsci.calendar.utoronto.ca/course/sta302h1) | Pick a path in each of statistics, programming, and linear algebra. Two courses at other campuses are listed as exclusions. |
| [ECO220Y1](https://artsci.calendar.utoronto.ca/course/eco220y1) | You need an economics path and a math path. The economics options have different grade thresholds, including 63%, 67%, and 80%. |
| [BIO230H1](https://artsci.calendar.utoronto.ca/course/bio230h1) | BIO130H1 and a chemistry path are both required. CHM138H1 and CHM139H1 still appear in the text, and their official pages show they are outside the current calendar. |
| [CHM136H1](https://artsci.calendar.utoronto.ca/course/chm136h1) | CHM135H1 is the prerequisite. The corequisite field describes recommended math preparation that may be required for later chemistry courses. |

## Run the audit

From the repository root, run these commands. The script reads the saved HTML and the cleaned inputs offline, then writes the audit files to `artsci/output/`.

```bash
python -m pip install -r artsci/requirements.txt
python artsci/audit.py
python -m unittest discover -s artsci -p 'test_audit.py'
```

[Saved HTML manifest](evidence/manifest.json) · [Input SHA-256 hashes](output/input_sha256.json) · [Audit summary JSON](output/summary.json) · [First-pass internal edges](output/internal_edges.csv)
