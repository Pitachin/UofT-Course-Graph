# The Arts & Science Prerequisite Network, with Just the Science Courses

What happens if I take the Arts & Science graph and keep just the science courses? I get **1,109 courses, 3,175 prerequisite edges, and 330 isolated courses**. The largest weakly connected component, or LCC, has **718 courses and 3,111 edges**. I started with the verified Possible network for the 2026–27 calendar and kept edges with both endpoints in the Science set. Every arrow runs from prerequisite to postrequisite, and it can represent one valid option. [Course calendar](https://artsci.calendar.utoronto.ca/search-courses) · [Caltech paper](https://arxiv.org/abs/2210.01269v3) · [Full A&S study](../POSSIBLE_RESEARCH.md)

## What I counted as science

I included courses that teach natural science, experimental or computational methods, math and statistics, or biomedical mechanisms. I checked the official program area, the course series, and the description. A clearly science-focused lab, research course, or special topic can count. I left out courses mainly about history, ethics, policy, commercialization, or career training, even when a science department runs the course. I went course by course for interdisciplinary subjects. An applied course can count if the main thing it teaches is an experimental, statistical, computational, or measurement technique. Broadly described topics, internships, and independent studies need enough detail to establish a science focus. I did this without using breadth categories. The results depend on where I drew these boundaries. [Official Program Areas A–Z](https://artsci.calendar.utoronto.ca/listing-program-subject-areas) · [Rules and course-level decisions](scope.py)

| Course series | Included / excluded | Examples |
|---|---:|---|
| PSY | 60 / 49 | PSY290H1 teaches behavioural neuroscience and PSY329H1 teaches experimental methods. PSY395H1 is mainly about neuroethics. |
| COG | 8 / 11 | COG260H1 teaches computation and cognition. COG403H1 covers probability and modelling. COG345H1 focuses on moral, social, and political questions. |
| GGR | 22 / 79 | GGR203H1 teaches climatology and GGR373H1 teaches GIS. GGR332H1 is about the social geography of climate change. |
| ENV | 18 / 52 | ENV316H1 teaches environmental measurement and lab methods. ENV422H1 is mainly environmental law. |
| MAT | 90 / 1 | MAT390H1 emphasizes historical questions. The description for MAT391H1 explicitly emphasizes the technical development of mathematics. |

I included 898 courses based on the core series and their content and another 211 after reviewing individual courses across subjects. Of the 4,259 excluded courses, 585 were variable topics, research courses, or placements with too little information to establish a science focus, and six had no usable description. The decision table keeps the course code, description, program-area links, catalogue page, evidence hash, and explanation. [Included courses](included_courses.csv) · [Excluded courses](excluded_courses.csv) · [All decisions](scope_decisions.csv) · [Cleaned course JSON](courses.json)

I kept **1,152 edges** from the full A&S graph in a separate table because one endpoint is in Science and the other is outside it. Of these, 1,075 point out of Science and 77 point in. The table includes the prerequisite text, the evidence behind the edge, and the reason the other course fell outside my scope. [Internal edges](edges.csv) · [Boundary edges](boundary_edges.csv) · [Full GraphML](full.graphml) · [LCC GraphML](lcc.graphml)

## What I found

### Which courses have the highest reverse PageRank?

| Rank | Course | PageRank on the paper’s scale |
|---:|---|---:|
| 1 | CHM135H1 · Chemistry: Physical Principles | 53.428 |
| 2 | BIO120H1 · Adaptation and Biodiversity | 43.660 |
| 3 | BIO130H1 · Molecular and Cell Biology | 36.349 |
| 4 | BIO230H1 · From Genes to Organisms | 33.520 |
| 5 | MAT158H1 · Analysis 1A | 33.403 |

PSL300H1 has the highest out-degree and total degree, both 73. STA255H1 has the highest directed betweenness at 649.595. In the full A&S graph, EAS103H1 leads in PageRank and ECO220Y1 leads in out-degree. ECO220Y1 is also in the Science graph, and its betweenness changes when I recompute it there. [Full rankings](rankings/rank_comparison.csv) · [Course centralities](course_centralities.csv) · [PageRank figure](figures/pagerank.svg)

### How much of the Science network starts with math?

MAT leads both reverse PageRank and out-degree among the 49 subject codes in the Science LCC. It supplies prerequisite options directly to **18 other subjects**. Taking all MAT courses as possible starting points, I can follow directed edges to 263 courses in 27 other subjects. That is **40.15%** of non-MAT courses in the LCC and **25.81%** across the full Science graph. Chemistry and biology are also important starting points, with the top four courses in the PageRank table. Reachability describes how far the published options go. A path can pass through options that a particular student can satisfy in other ways. [Subject rankings](interdependence/area/rankings.csv) · [Reachability results](research_questions.json)

### Is statistics a bridge between subjects?

STA ranks third in subject betweenness. It points directly to 16 other subjects and can reach 119 courses in 21 other subjects. STA255H1 ranks first in course-level betweenness, while HMB leads at the subject level. Several parts of the curriculum have this bridge role. [Subject rankings](interdependence/area/rankings.csv) · [Course betweenness rankings](rankings/betweenness.csv)

### How do MAT, CSC, and STA depend on one another?

These counts are directed course-level edges within the Science LCC. Rows are prerequisite subjects and columns are postrequisite subjects.

| Prerequisite → postrequisite | MAT | CSC | STA |
|---|---:|---:|---:|
| MAT | — | 89 | 76 |
| CSC | 6 | — | 26 |
| STA | 0 | 44 | — |

MAT supplies many prerequisites to both subjects. CSC and STA are connected in both directions, with 44 edges from STA to CSC and 26 the other way. Inverse surprisal also takes subject size into account. MAT → STA scores 0.3022 and MAT → CSC scores 0.2680. [Edge counts and inverse surprisal](math_csc_sta_dependencies.csv)

### How do physical science and life science connect?

I counted Earth and environmental sciences separately here. In the Science LCC, **57 edges** go from physical science to life science, compared with **three** in the reverse direction. Chemistry provides most of the links into pharmaceutical chemistry (PHC, 31 edges) and biochemistry (BCH, 12 edges). Earth and environmental science has zero edges into life science and seven in the reverse direction, mostly from EEB and BIO into ENV. If I combine physical science with Earth and environmental science, the counts are 57 toward life science and ten toward the combined group. These broad groups are just for this question. The main interdependence matrix uses the original subject codes. [Edges between domains](cross_domain_edges.csv) · [Domain figure](figures/science_domain_edges.svg)

## Sections II–V · Comparison with the full A&S network

| Metric | Science | Full Arts & Science |
|---|---:|---:|
| Courses / edges | 1,109 / 3,175 | 5,368 / 7,386 |
| Isolated courses | 29.76% | 50.69% |
| Directed density | 0.002584 | 0.000256 |
| Weakly connected components | 345 | 2,830 |
| LCC courses / edges | 718 / 3,111 | 2,020 / 6,643 |
| Share of courses in the LCC | 64.74% | 37.63% |
| Mean LCC in-degree and out-degree | 4.333 | 3.289 |
| Pearson r for LCC in-degree and out-degree | −0.1392 | −0.0387 |
| Pearson r for LCC PageRank and betweenness | 0.2404 | 0.2320 |
| Sink-removal layers | 9 | 9 |
| Components with a cycle | 0 | 1 |

The Science graph is denser, and more of its courses sit in one connected component. This compares an induced subgraph with its parent graph, so the differences reflect which courses and edges are kept. I ran all the calculations again on the Science graph and used the full graph’s results for comparison. [Comparison CSV](comparison.csv) · [Full statistics](summary.json)

- **Degree and centrality.** I checked degree totals and decomposition using Eqs. (3)–(15). In the Science LCC, 32.59% of courses have one or two prerequisite options in the graph and 53.90% are sinks. For the 37 courses with total degree of at least 30, out-degree makes up 92.81% of their combined total degree. I used Eqs. (16)–(21) for reverse PageRank and directed shortest-path betweenness. Normalized PageRank differed from a separate calculation on the reversed graph by at most 2.53 × 10⁻¹⁴. The usual Pearson p-values are reported for descriptive context. [Degree distributions](degree_distributions.csv) · [Decomposition figure](figures/degree_decomposition.svg) · [Centrality scatter plot](figures/centrality_scatter.svg)
- **Power laws.** I followed Eqs. (8)–(9) and the CSN method the paper cites. I used discrete maximum likelihood, selected the cutoff by KS distance, and refitted each model over 1,000 semiparametric bootstrap samples. At the 0.10 threshold, the test rejects the power-law fit for out-degree and fails to reject it for in-degree or total degree. The fitted in-degree tail has just six courses. The full A&S graph’s separate fit rejected the total-degree tail. These tests are about the tail above the estimated cutoff. [CSN method](https://doi.org/10.1137/070710111) · [Fits and intervals](power_law_fits.csv) · [CCDF figure](figures/power_law_ccdfs.svg)

| Science LCC degree | Cutoff | Courses in tail | Exponent | KS | Bootstrap p |
|---|---:|---:|---:|---:|---:|
| In | 17 | 6 | 20.195 | 0.0541 | 0.545 |
| Out | 2 | 236 | 1.677 | 0.0949 | 0 / 1,000 |
| Total | 8 | 255 | 2.466 | 0.0395 | 0.162 |

- **Layers.** The full Science graph is a DAG. Both courses in the parent graph’s HIS394H1 ↔ HIS481H1 cycle are outside the Science scope. Repeatedly removing sinks from the Science LCC, as in Eqs. (22)–(30), gives nine layers of 7, 10, 13, 21, 18, 27, 52, 183, and 387 courses. To get the layers for a subject, I take its intersection with each global layer. [Course layers](topological_strata.csv) · [MAT reduced layers](reduced_hierarchies/MAT.csv) · [Layer figure](figures/topological_strata.svg)
- **Possible hidden prerequisites.** Starting with Eq. (29), I flagged courses in the same subject and adjacent layers that share a substantive word in their titles and have neither an explicit prerequisite mention nor an existing directed path. This produced **630 pairs** for further checking against course content or instructor judgment. They stay in a separate list. [Candidate pairs](hidden_prerequisite_candidates.csv)
- **Subject interdependence and mutual cliques.** I used Eqs. (31)–(34) to calculate inverse surprisal from course-level edge counts and subject sizes. The 49 subjects in the LCC have 184 directed links between distinct subjects. A mutual clique needs links in both directions between every pair. Both largest cliques have four subjects. They are BCH–CSB–MGY–PSL and CSB–HMB–MGY–PSL. [Full matrix](interdependence/area/inverse_surprisal.csv) · [Heatmap](figures/area_heatmap.svg) · [Subject GraphML](interdependence/area/network.graphml) · [Maximum mutual cliques](maximum_mutual_cliques.json)

## Run the analysis

I reused the original A&S code for the math and plots. This study adds the Science selection, the edge boundary, and the comparison across broad science domains. The inputs are the verified A&S graph and saved catalogue HTML. The results depend on how much of the parent graph has been verified. Figures are available in PNG and SVG.

```bash
python -m pip install -r artsci/requirements.txt -r artsci/requirements-research.txt
python artsci/science/run.py --bootstrap 1000 --seed 221001
python -m unittest discover -s artsci/science -p 'test_*.py'
```

Still developing.

