# Arts & Science Possible Prerequisite Network

I wanted to see what the Arts & Science curriculum looks like once the prerequisite options are on a graph. I used the 2026–27 calendar and checked the earlier matches against the saved course text. Each listed course gets one node. An arrow goes from prerequisite to postrequisite, and it can represent one valid option in a larger requirement. I grouped courses by `subject_code`, so MAT and APM count as separate subjects. [Course calendar](https://artsci.calendar.utoronto.ca/search-courses) · [Caltech paper, Sections II–V](https://arxiv.org/abs/2210.01269v3)

## Which edges made it in?

I revisited 2,502 unconfirmed pairs and verified **1,790**, ruled out **one**, and left **711** flagged for review. When the official wording clearly names a valid option but the brackets, grade threshold, or exact credit combination are ambiguous, I keep the edge with the label `possible_membership_only`. The original wording and the position of the course code are saved with each new edge. Of the remaining cases, 669 involve complex text with unclear scope and five involve a prerequisite/corequisite conflict. I checked that an official prerequisite mention could be separated from any negation, recommendation, or concurrent-enrolment language. [Review of all 2,502 pairs](possible_research/review_of_2502_pairs.csv) · [New edge evidence](possible_research/new_edge_evidence.json) · [Pairs still to check](possible_research/still_unconfirmed.csv)

| Metric | Full Possible graph | Largest weakly connected component (LCC) |
|---|---:|---:|
| Courses | 5,368 | 2,020 |
| Edges | 7,386 | 6,643 |
| Isolated courses | 2,721 (50.69%) | 0 |
| Weakly connected components | 2,830 | 1 |

The LCC contains 37.63% of the courses and 89.94% of the edges. I use it for the main analyses in Sections III–V. The graph still has the HIS394H1 ↔ HIS481H1 cycle, which comes from two valid options involving an instructor-permission alternative and a credit pool. [Full GraphML](possible_research/analysis/full.graphml) · [LCC GraphML](possible_research/analysis/lcc.graphml) · [Original wording for the cycle](possible_research/possible_cycles.json)

## Section III · Degree, power laws, and centrality

- **Degree.** I used Eqs. (3)–(15) to calculate the distributions and check the degree totals and decomposition. Mean in-degree and out-degree in the LCC are both **3.2886**. Of the courses, 44.06% have one or two prerequisite options in the graph and 61.39% have no postrequisites. For the 109 courses with total degree of at least 19, out-degree accounts for 90.80% of their combined total degree. [Distribution and decomposition figure](possible_research/analysis/figures/degree_decomposition.svg) · [PMF and CCDF](possible_research/analysis/degree_distributions.csv)
- **Correlations.** In-degree and out-degree have Pearson $r=-0.0387$ and a conventional two-sided $p=0.0819$. PageRank and betweenness have Pearson $r=0.2320$. Both use 2,020 courses. Course observations depend on one another through the graph, so I report the usual p-values for descriptive context. [Full statistics](possible_research/analysis/summary.json) · [Centrality scatter plot](possible_research/analysis/figures/centrality_scatter.svg)
- **Centrality.** I used Eqs. (16)–(18) to calculate reverse PageRank with $\alpha=0.85$ and $\phi=1$. After normalization, the largest difference from NetworkX PageRank on the reversed graph was $4.21\times10^{-14}$. For Eqs. (19)–(21), I used unweighted directed shortest paths and reported both raw and normalized betweenness. EAS103H1 had the highest PageRank (55.7719). ECO220Y1 led in out-degree (147), total degree (158), and betweenness (1,073.87). BIO230H1 was the only course in the top 20 for both PageRank and betweenness. [Course centralities](possible_research/analysis/course_centralities.csv) · [Full rankings](possible_research/analysis/rankings/rank_comparison.csv) · [PageRank figure](possible_research/analysis/figures/pagerank.svg)

For the power-law analysis in Eqs. (8)–(9), I used the Clauset–Shalizi–Newman method. I fitted the discrete model by maximum likelihood, chose $k_{\min}$ by the KS distance, and used 1,000 semiparametric bootstrap samples for each degree measure, refitting the cutoff and exponent each time. The rejection threshold is 0.10. I also compared AIC for exponential and lognormal tails using likelihoods conditional on the observed cutoff. [Fit results](possible_research/analysis/power_law_fits.csv) · [Fit plots](possible_research/analysis/figures/power_law_ccdfs.svg) · [Original fit method](https://doi.org/10.1137/070710111)

| Degree | Cutoff | Courses in tail | Exponent | KS | Bootstrap p | Result |
|---|---:|---:|---:|---:|---:|---|
| In | 17 | 12 | 15.184 | 0.0596 | 0.431 | Fail to reject, with only 12 courses in the tail |
| Out | 2 | 567 | 1.780 | 0.0446 | 0 / 1,000 | Reject |
| Total | 10 | 383 | 2.684 | 0.0413 | 0.036 | Reject |

For out-degree, none of the 1,000 simulations produced a KS statistic at least as large as the observed one. The upper end of the 95% binomial Monte Carlo interval was about 0.00368. The in-degree result applies to the fitted tail of 12 courses.

## Section IV · Layers and possible hidden prerequisites

The paper builds layers by repeatedly removing sinks from a DAG. For this part, I condensed the strongly connected components and kept the original graph for degree, centrality, and subject analysis. HIS394H1 and HIS481H1 share one block. All other courses have their own block. Eqs. (22)–(28) put the 2,019 blocks into **nine layers**, and every edge between blocks points to a later layer. The two HIS courses share their layer, with the cycle recorded separately. For Eq. (30), I took each subject’s intersection with the global layers. [Course layers and blocks](possible_research/analysis/topological_strata.csv) · [Layer sizes](possible_research/analysis/strata_sizes.csv) · [MAT reduced hierarchy](possible_research/analysis/reduced_hierarchies/MAT.csv) · [Condensation graph](possible_research/analysis/scc_condensation.graphml)

The paper uses Eq. (29) and subject expertise to look for hidden prerequisites. I flagged **2,995 pairs** from the same subject in adjacent layers that share a substantive word in their titles and have neither an explicit mention in the prerequisite field nor an existing directed path. The list is a starting point for reading course descriptions and comparing the material. [Potential hidden prerequisites](possible_research/analysis/hidden_prerequisite_candidates.csv) · [Layers figure](possible_research/analysis/figures/topological_strata.svg)

## Section V · Subject interdependence

Following Eqs. (31)–(34), I used $p_{ab}=m_{ab}/(n_an_b)$ from the LCC’s edge counts and subject sizes. The inverse surprisal is $1/[-\ln(p_{ab})]$, with zero dependence at $p=0$ and infinity at $p=1$. The matrix retains its diagonal. Subject centrality and mutual cliques use a binary directed graph without self-loops. A mutual clique requires an edge in both directions for every subject pair.

The graph has 96 subjects and 294 directed links between subjects. MAT leads in subject out-degree and PageRank. HMB has the highest betweenness and ties ENV for the highest in-degree. ENG → JFL has infinite inverse surprisal because each subject has one course and there is one edge between them. The two largest mutual cliques each have four subjects, BCH–CSB–MGY–PSL and CSB–HMB–MGY–PSL. [Interdependence matrix](possible_research/analysis/interdependence/area/inverse_surprisal.csv) · [Subject sizes](possible_research/analysis/interdependence/area/group_sizes.csv) · [Subject rankings](possible_research/analysis/interdependence/area/rankings.csv) · [Heatmap](possible_research/analysis/figures/area_heatmap.svg) · [Maximum mutual cliques](possible_research/analysis/maximum_mutual_cliques.json)

## Run the analysis

I reused the degree, centrality, fitting, stratification, matrix, and plotting code from reference commit `11d437e`. The choices specific to A&S are using verified prerequisite options, grouping by subject code, condensing the cycle for stratification, and keeping the hidden-prerequisite candidates in a separate table. The saved inputs, fixed seed, and listed dependencies let me rerun the analysis offline. The outputs include 12 figures in both PNG and SVG, statistics in CSV and JSON, and GraphML.

```bash
python -m pip install -r artsci/requirements.txt -r artsci/requirements-research.txt
python artsci/possible_review.py
python artsci/analyze_possible.py --bootstrap 1000 --seed 221001
python -m unittest discover -s artsci -p 'test_*.py'
```

