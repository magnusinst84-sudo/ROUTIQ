# ROUTIQ literature survey (for a paper)

Built from searches run in this session. "Verified" means I saw the paper's page, text or reference list in a result. "Unverified" means I know of it or saw it mentioned, but did not open it. **Do not put anything in a reference list until you have opened it yourself and copied the details from the source.**

## 1. Read this first

1. **My earlier `literature_review.md` overstated your novelty. Retract its "gap" claims.** It said almost nothing combines news-derived crime locations with official statistics for safe routing. A Delhi system (S5 below) lists crime news, NCRB statistics and traffic information as inputs to a safe-routing system. Safe routing from crime data is an established topic; your paper cannot claim to introduce it.
2. **Every entry in `literature_review.md` is unverified**, because it was written from search snippets. Treat it as a reading list, not a bibliography.
3. **You currently have no evaluation results.** A paper needs numbers: extraction and geocoding accuracy, route-level trade-offs, traffic-fallback error. Section 6 lists what to produce. The survey cannot substitute for that.
4. Say "exposure to reported incidents", never "safer", unless you have evidence about actual safety. Your data cannot show that.

## 2. Verified sources

### A. Safe and crime-aware routing

| ID | Source | What it gives you | Status |
|---|---|---|---|
| S1 | Galbrun, Pelechrinis, Terzi. "Safe Navigation in Urban Environments". UrbComp workshop, 2014. cs.uic.edu/~urbcomp2013/urbcomp2014/papers/Galbrun_Safe%20Navigation.pdf | Early formulation: risk model on the street network from Chicago and Philadelphia crime data, bicriteria trade-off of length against risk. The baseline to compare against | Verified. A journal extension probably exists; unverified |
| S2 | "SafeRoute: Learning to Navigate Streets Safely in an Urban Environment". arXiv:1811.01147 | Deep reinforcement-learning approach with safety and efficiency reward, compared against S1's SafePath | Verified existence; authors and venue not shown, look up before citing |
| S3 | Theron and Breetzke (2024). "What's the safest way home? Mapping safe transport routes in South Africa with (and without) crime data". link.springer.com/article/10.1007/s12198-024-00278-4 | Closest to your "no data is not safe" theme: compares routes built with crime data, facilities only, and both. Its related-work section names more prior work to follow up | Verified; confirm journal name |
| S4 | "Crime-Avoiding Routing Navigation", FIU, IPSI, 2024. par.nsf.gov/biblio/10517978-crime-avoiding-routing-navigation | Crime-type weighting, temporal effects, block-level aggregation | Verified; check venue and authors |
| S5 | Kaur, Goyal, Gunturi, Saini, Sanadhya, Gupta, Ratra. "A Navigation System for Safe Routing" (system demonstration, IIIT Delhi, IIT Ropar, IGDTUW). hull-repository.worktribe.com/OutputFile/4401504 | **Your closest competitor.** Delhi only. Crime news 2016 to 2020 with SpanBERT address NER and a geocoder, NCRB 2019 district statistics listed as a source, traffic-police tweets for congestion, a per-edge safety score, and a length-constrained safest-path optimisation | Verified (read the text). Venue and year not shown |

What S5 lacks, which is where ROUTIQ could differ: no confidence tiers or abstention, crime type not used in the score (binary incident presence), no description of how NCRB figures enter the score, no verification step against extraction errors, no handling of traffic data quotas, one city.

References inside S5 you should open next (verified as printed in its reference list):
- Kaur, Goyal, Gunturi. "Finding the most navigable path in road networks". GeoInformatica 25, 207 to 240, 2021.
- Kim, Cha, Sandholm. "SocRoutes: Safe routes based on tweet sentiments". WWW '14 Companion, 179 to 182, 2014.
- de Souza et al. "Better safe than sorry: a vehicular traffic re-routing based on traffic conditions and public safety issues". J. Internet Services and Applications 10, 2019.
- Gavalas et al. "Approximation algorithms for the arc orienteering problem". Information Processing Letters 115(2), 313 to 315, 2015.

### B. Extracting crime locations from news (India)

| ID | Source | What it gives you | Status |
|---|---|---|---|
| N1 | "An End-to-End Framework for Dynamic Crime Profiling of Places". arXiv:2111.10549 | 345,448 articles from six English dailies, crime score per location, a heuristic for Indian place words such as Nagar, Vihar, Chowk | Verified existence; authors not seen |
| N2 | Dasgupta, Naskar, Saha, Dey (TCS). COLING 2018 system demonstration. aclanthology.org/C18-2023 | Crime information extraction from multiple news sources | Verified existence; confirm exact title |
| N3 | Arulanandam, Savarimuthu, Purvis. Theft information from online newspapers using NER and CRF (about 2014). bastintonyroy.github.io/files/papers/2014/55.pdf | Early NER-for-crime baseline across NZ, Australia and Indian papers | Verified existence; confirm title and venue |
| N4 | Gohel (2018), M.Tech dissertation, DA-IICT: crime information extraction from NDTV and Indian Express articles. ir.daiict.ac.in | Reports about 95% precision and recall for crime location on about 1,000 hand-tagged articles. Use only as a rough benchmark for span-level extraction | Verified; thesis, not peer reviewed |

Do not cite as research: an IIT Kanpur 2014 course report on safest-path identification, and a low-tier Zenodo paper on crime hotspots and secure routes. They show the idea is old and shallow, nothing more.

### C. Bias, feedback loops and fairness

| ID | Source | Use | Status |
|---|---|---|---|
| F1 | Ensign, Friedler, Neville, Scheidegger, Venkatasubramanian. "Runaway Feedback Loops in Predictive Policing". PMLR 81:160 to 171, 2018 (FAT* 2018). arXiv:1706.09847 | Mechanism behind PRD Risk 4: discovered versus reported incidents, and why reporting alone does not remove the loop | Verified |
| F2 | Lum and Isaac. "To Predict and Serve?". Significance 13(5), 14 to 19, 2016. doi:10.1111/j.1740-9713.2016.00960.x | Police-recorded data are biased, and citizen reports are biased too | Verified |

### D. Traffic, ETA and route planning

| ID | Source | Use | Status |
|---|---|---|---|
| T1 | Derrow-Pinion et al. "ETA Prediction with Graph Neural Networks in Google Maps". CIKM 2021. doi:10.1145/3459637.3481916, arXiv:2108.11482 | Production ETA system; supports the point that time of day dominates travel-time prediction | Verified |
| T2 | Bast et al. "Route Planning in Transportation Networks". arXiv:1504.05140 (2015) | Standard survey for time-dependent and multicriteria routing. Full author list and the later book-chapter version not confirmed | Verified existence |
| T3 | Xue, Tan, Ma, Ukkusuri. "Data Mining in Transportation Networks with Graph Neural Networks: A Review and Outlook". arXiv:2501.16656 (2025) | Recent review of traffic prediction, a background citation | Verified; preprint |

## 3. How your project compares

| Claim | Safe to make? |
|---|---|
| Safe routing from crime data | No, well established (S1 to S5) |
| Using news plus official statistics for routing | No, S5 and N1 already combine news with NCRB-type data |
| A Chennai system with Tamil and English place naming and police-jurisdiction partition | Yes, if you demonstrate it and show the naming problem is real |
| Explicit confidence tiers, with "no data" never treated as "low risk", carried into the routing cost | Plausible, but check S3 and search for abstention and uncertainty-aware routing before claiming it |
| Extraction that can only return verified substrings of the source | Plausible as an engineering contribution; show measured results |
| Quota-aware, fallback-chained traffic data for a low-budget system | Practical contribution; evaluate the fallback error to make it a result |
| Combined traffic and safety in one cost function | Weak alone; S5 and de Souza et al. touch traffic and safety |

A defensible framing is "a low-resource, uncertainty-honest safe-routing pipeline for an Indian metro, with measured data-quality limits", not "a new safe-routing method". Whether a venue accepts that depends on your evidence.

## 4. Not yet searched (do these next)

| Topic | Where | Example queries |
|---|---|---|
| Uncertainty and missing data in safe routing | Google Scholar, ACM DL | "uncertainty-aware safe routing", "routing under missing risk data", "abstention route recommendation" |
| Other Indian safe-routing work, women's safety navigation, Chennai-specific work | Scholar, arXiv | "safe route Indian city crime", "women safety navigation India", "Chennai crime spatial analysis" |
| Geoparsing and gazetteers, informal place names | ACL Anthology | "geoparsing evaluation", "toponym resolution", "informal place names gazetteer India" |
| Media coverage bias and underreporting in India | Scholar, SSRN | "news coverage crime rates bias", "underreporting FIR India" |
| Multi-criteria and Pareto routing | Scholar | "bicriteria shortest path crime", "Pareto route planning risk" |
| Spatial unit and normalisation (modifiable areal unit problem) | Scholar | "MAUP crime mapping", "crime rate per population small areas" |
| Open crime-data limits, TN data | OpenCity | the Tamil Nadu crime PDFs found in the earlier data check |

Method: search in Google Scholar, Semantic Scholar, ACM Digital Library, IEEE Xplore, arXiv and the ACL Anthology; then snowball by reading the reference lists of S3 and S5 and checking who cites S1. Keep a spreadsheet: citation, DOI or URL, claim you use it for, verified (yes/no), read in full (yes/no).

## 5. Candidates I know of but did not verify here

Find each one yourself before use: Richardson, Schultz and Crawford, "Dirty Data, Bad Predictions" (2019); Chouldechova, "Fair prediction with disparate impact" (2017); Kleinberg et al., "Inherent trade-offs in the fair determination of risk scores" (arXiv:1609.05807); Gritta et al., "What's missing in geographical parsing?" (2018); a journal extension of S1 by the same authors; any older entries from `literature_review.md` you still want, after opening each one.

## 6. Evidence a paper would need

1. **Extraction and geocoding accuracy**: at least 100 to 200 labelled articles (the gate's 50 is the floor), reported with intervals and failure categories, and the hallucination or rejection rate if a model is used.
2. **Route-level trade-off**: for a set of origin-destination pairs, the extra travel time against the reduction in reported-incident exposure across your α settings.
3. **Traffic fallback error**: hold out some polled roads, predict their speed with the proxy and static fallbacks, and report the error against live readings. This uses data you already collect.
4. **Ablation**: excluding insufficient-data edges versus imputing a default, to show the confidence-tier design matters.
5. **Coverage**: the share of roads and demo area inside police polygons, and the share of localities in each confidence tier.
6. **Limitations and ethics**: reporting bias, area stigma, no ground truth for actual safety, data licences.

## 7. Where to publish (unverified; check calls and deadlines)

Plausible categories: urban-computing or GIS workshops attached to larger conferences, applied-ML or AI-for-social-good workshops, fairness and equity venues, transportation or geo-information journals, and regional or student tracks. Avoid venues that offer fast acceptance for a fee; the BEIESP-style source above is the kind of venue to stay away from. Ask your guide for two or three concrete venues and read their recent accepted papers to calibrate the bar.

## 8. Next steps this week

1. Open S3 and S5 in full and read their related-work sections.
2. Run the searches in section 4 and fill the spreadsheet.
3. Decide your contribution statement in one sentence, then check it against S3 and S5.
4. Plan the experiments in section 6 so the data you collect now supports them.

## Update (December 2026): positioning after decision D8

The official-statistics layer is deferred, so version 1 is a single news-derived layer with explicit confidence. Frame the contribution as a confidence-aware, evidence-limited safe-routing pipeline for an Indian metro (span-verified extraction, explicit handling of missing evidence, measured traffic fallback error), not as a two-layer baseline-plus-overlay method. Re-check this framing against the Delhi system and Theron and Breetzke before writing the introduction. The unsearched topics in section 4 remain open.
