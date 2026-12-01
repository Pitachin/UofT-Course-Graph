# Checking the Arts & Science Prerequisite Network

I went back to the saved 2026–27 Arts & Science calendar pages and checked how I was turning prerequisite text into edges. Both graphs use the same 5,368 courses, and every arrow points from prerequisite to postrequisite. I grouped courses by their `subject_code` and kept department information in the audit records. References outside A&S still count when working out which prerequisite paths are valid. [Original audit and scope](README.md) · [Official calendar notation](https://artsci.calendar.utoronto.ca/how-use-calendar)

## Where the earlier counts came from

| First-pass graph | Pair had a mention flagged for review | Pair had no mention flagged for review | Total |
|---|---:|---:|---:|
| Included as an edge | 8 | 7,107 | 7,115 |
| Left out of the graph | 998 | 3 | 1,001 |
| Total | 1,006 | 7,110 | 8,116 |

The same code can appear more than once in a course’s prerequisite field. For eight pairs, one mention was clear enough to add an edge and another still needed review. Of the other three pairs left out, two explicitly allowed concurrent enrolment and one was recommended preparation. [Pair-by-pair review](networks/all_internal_pairs.csv) · [Original text and individual mentions](networks/review_evidence.json)

Of the original 1,006 flagged pairs, **431** had at least one prerequisite clause I could verify, **15** had a clear reason to leave them out, and **560** still needed review. I also rechecked all 7,115 earlier edges and flagged 1,949 for issues such as partly parsed sentences, unclear credit pools, student-specific paths, grade thresholds, or substitutions. The pair-by-pair table tracks the overlap between those groups. The revised Possible graph kept 5,166 earlier edges and added 430 newly confirmed ones. [Pair-by-pair review](networks/all_internal_pairs.csv) · [Validation summary](networks/summary.json)

| What happened to the 7,115 earlier edges | Count |
|---|---:|
| Mandatory prerequisite | 955 |
| Alternative prerequisite | 3,850 |
| Conditional prerequisite | 106 |
| Option in a credit pool or course-count requirement | 255 |
| Still needs review | 1,949 |

## Spot checks and rule changes

I picked 20 courses from the 2,581 reused records and focused on cases where the parser could easily get the meaning wrong. The sample covered four cases of AND/OR grouping, four grade thresholds, three credit pools, five program or student-specific branches, two conditional substitutions, one explicit exclusion, and one permission route. I compared the official text on the course pages or search cards against the old grouping, roles, scope, and grade thresholds. Eight records matched, ten needed a correction or a missing option added, and two had identifiable options with unclear grade scope. These were deliberately tricky examples, so the counts describe this sample. I checked HIS481H1 separately to verify the cycle. [Sample checks, HTML hashes, original expressions, and decisions](networks/sample_reviews.json)

- **Grouping.** For EST200H1, EST100H1 and EST101H1 form one path. Instructor permission is another. For BCH311H1, the two UTSC courses belong to the same option. The old parser left one of them unparsed.
- **Grades.** CHM237H1 requires at least 63% in CHM236H1. One math route for STA357H1 requires an 80% average across two courses. I left the scope of MAT347Y1’s 85% condition open for review.
- **Credit pools.** CRI322H1 asks for 1.0 credit from three half-credit courses, so any two will do. HPS444H1 also requires at least 0.5 credit from courses at the 300 level or above.
- **Programs and substitutions.** BCH473Y1 has separate Major and Specialist paths. The program and 9.0-credit conditions for CSC384H1 apply to the stated substitutions. ECO475H1 explicitly excludes STA302H1 as preparation.

Of the 8,116 internal course pairs, 2,502 still needed review and 18 were confirmed as mentions in another context. I recorded one main issue per flagged pair. These were credit pools or open lists (1,493), bracket or punctuation grouping (256), programs or substitutions (220), grade scope (196), permission or equivalency (196), and other cases such as recommendations, corequisites, and annotations (141). [Pairs still to check](networks/unconfirmed_pairs.csv) · [Breakdown of issues](networks/summary.json)

## How I built the two graphs

**Possible Prerequisite Network.** I added an edge when the official wording supported an exact course code as a prerequisite or a valid option. I used either a rule that accounted for the full clause or a direct check of the original text. An edge needs evidence of prior completion. Recommendations, concurrent options, exclusions, and unresolved conflicts between prerequisite and corequisite fields stay in the audit. When the text confirms an option but leaves its AND/OR grouping or grade threshold unclear, the edge records that limitation. The graph uses the simple directed representation from Section II of the Caltech paper. The course records keep the OR branches, grades, conditions, and credit pools. [Paper](https://arxiv.org/abs/2210.01269v3) · [Possible edges](networks/possible_edges.csv) · [Course-level decisions](networks/course_certificates.json)

**Mandatory Prerequisite Network.** A course gets an edge if every valid route in the published calendar requires it first. For AND, I take the union of the required courses. For OR, I take the intersection. Permission or equivalency by itself requires no named course. Where the general route and student-specific routes are complete, I intersect them too. A course is essential to a closed credit pool if removing it makes the credit target unattainable. Open-ended or partly verified requirements stay outside this test. I evaluate all published options, including other campuses, old codes, permissions, and equivalencies, before filtering the graph to A&S. Individual exceptions that the calendar does not publish are outside this scope. [Mandatory edges](networks/mandatory_edges.csv)

Each edge has one primary label. I give priority to mandatory edges, followed by conditional edges, credit-pool options, and alternatives. I kept secondary labels too, because an option can be both conditional and part of an OR branch. The Possible graph has 956 mandatory, 117 conditional, 352 credit-pool, and 4,171 alternative edges.

## What the graphs look like

| Metric | Possible | Mandatory |
|---|---:|---:|
| Courses | 5,368 | 5,368 |
| Edges | 5,596 | 956 |
| Courses in the largest weakly connected component | 1,581 (29.45%) | 154 (2.87%) |
| Edges in the largest weakly connected component | 5,154 (92.10%) | 213 (22.28%) |
| Weakly connected components | 3,402 | 4,565 |
| Isolated courses | 3,298 (61.44%) | 4,412 (82.19%) |
| Self-loops | 0 | 0 |
| Components with a cycle | 1 | 0 |
| Directed acyclic graph | No | Yes |

HIS481H1 is one prerequisite option for HIS394H1, which also has an instructor-permission route. HIS394H1 is one of the courses that can count toward the credit pool for HIS481H1. Those two options create a cycle in the Possible graph. Each requirement has another valid route, so neither edge is mandatory. [HIS394H1](https://artsci.calendar.utoronto.ca/course/his394h1) · [HIS481H1](https://artsci.calendar.utoronto.ca/course/his481h1) · [Cycle and official wording](networks/possible_cycles.json)

[Possible GraphML](networks/possible.graphml) · [Mandatory GraphML](networks/mandatory.graphml) · [Possible largest component](networks/possible_lcc.csv) · [Mandatory largest component](networks/mandatory_lcc.csv) · [Graph statistics](networks/summary.json)

## Run the checks

Use the Python dependencies from the original audit. These commands use the saved audit output and HTML, so they can run offline.

```bash
python artsci/networks.py
python -m unittest discover -s artsci -p 'test_*.py'
```

