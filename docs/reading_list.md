# Reading list: what to read next, by question

Found on 2026-11-26 by three web searches, one per theme. Every paper below was seen on a real page (the link). Where
a one-line finding came only from a search summary, not from the page, it says "(from a summary)": read the paper
before quoting it. Papers already in `notes/kelpwatch_annotated_bibliography.md` are not repeated.

## Read these first

1. Stehman and Foody 2019, the standard for map accuracy assessment (NAIP check).
2. Marsocci et al. 2024, PANGAEA: foundation models often do not beat a plain supervised model (Q1).
3. Rey et al. 2025, uncertainty of Earth observation segmentation models: the closest precedent for Q2.
4. Castorani et al. 2022: waves and nutrients, not temperature alone, synchronize California kelp (Q3).
5. Bell and Siegel 2022: nutrient supply drives canopy above 1 km in the Santa Barbara Channel (Q3).
6. Pyper and Peterman 1998: how to correlate two autocorrelated time series (Q3 method).
7. Guo et al. 2017: how to measure and fix a network's confidence (Q2).

## Q1: does the model beat simple methods?

- **Herzog, Bastani, Zhang et al. 2025.** OlmoEarth: Stable Latent Image Modeling for Multimodal Earth Observation.
  arXiv 2511.13655. https://arxiv.org/abs/2511.13655. The model used here; best on most of its own benchmark tasks.
- **Marsocci, Jia, Le Bellier et al. 2024.** PANGAEA: A Global and Inclusive Benchmark for Geospatial Foundation
  Models. arXiv 2412.04204. https://arxiv.org/abs/2412.04204. Foundation models do not consistently beat a UNet, even
  with few labels. Supports reporting our "not shown" Q1 result plainly.
- **Rolf, Proctor, Carleton et al. 2021.** A generalizable and accessible approach to machine learning with global
  satellite imagery (MOSAIKS). Nature Communications. https://pmc.ncbi.nlm.nih.gov/articles/PMC8292408. Random
  features plus a linear model match deep networks on many tasks: a published simple baseline that holds up.
- **Rolf, Klemmer, Robinson, Kerner 2024.** Position: Mission Critical, Satellite Data is a Distinct Modality in
  Machine Learning. ICML 2024. https://proceedings.mlr.press/v235/rolf24a.html. Framing: satellite data needs its own
  evaluation, including transfer to new places.
- **Szwarcman, Roy, Fraccaro et al. 2024.** Prithvi-EO-2.0. arXiv 2412.02732. https://arxiv.org/abs/2412.02732. The
  main non-Ai2 foundation model, for the comparison family.
- **Bastani, Wolters, Gupta et al. 2023.** SatlasPretrain. ICCV 2023. https://arxiv.org/abs/2211.15660. Ai2's earlier
  dataset, which pairs Sentinel-2 with NAIP.

## Q2: does confidence show where the map is wrong?

- **Guo, Pleiss, Sun, Weinberger 2017.** On Calibration of Modern Neural Networks. ICML 2017.
  https://proceedings.mlr.press/v70/guo17a.html. Networks are overconfident; temperature scaling fixes most of it.
- **Lakshminarayanan, Pritzel, Blundell 2017.** Deep Ensembles. NeurIPS 2017. https://arxiv.org/abs/1612.01474.
  Several runs together give better uncertainty than one: relevant to our five base runs.
- **Geifman and El-Yaniv 2017.** Selective Classification for Deep Neural Networks. NeurIPS 2017.
  https://arxiv.org/abs/1705.08500. The framework behind "check the least confident cells first" (risk against
  coverage).
- **Rey, Mnih, Neumann et al. 2025.** Uncertainty evaluation of segmentation models for Earth observation. arXiv
  2510.19586. https://arxiv.org/abs/2510.19586. Benchmarks whether satellite segmentation models flag their own
  errors; that transformers do it better than convolutional models is (from a summary).
- **Gonzalez-Calabuig, Cohrs, Nedungadi et al. 2025.** SHRUG-FM: Reliability-Aware Foundation Models for Earth
  Observation. arXiv 2511.10370. https://arxiv.org/abs/2511.10370. Confidence alone is weak in new places; adding
  out-of-distribution detection helps.
- **Tuia, Volpi, Copa, Kanevski, Munoz-Mari 2011.** A survey of active learning algorithms for supervised remote
  sensing image classification. IEEE J-STARS. https://arxiv.org/abs/2104.07784. The main citation for labeling the
  least certain pixels first.
- **Bai, Wu, Xu et al. 2024.** Neyman allocation stratified sampling active learning. arXiv 2405.17734.
  https://arxiv.org/abs/2405.17734. Confidence-guided sampling that still gives an unbiased error rate: the point to
  make if a checker starts with the least confident cells.

## The NAIP check: judging a map when the reference is imperfect

- **Stehman and Foody 2019.** Key issues in rigorous accuracy assessment of land cover products. Remote Sensing of
  Environment 231, 111199. https://ntrs.nasa.gov/citations/21782691635732. Sampling design, response design (how
  reference labels are made) and analysis; its scope is (from a summary).
- **Stehman and Czaplewski 1998.** Design and analysis for thematic map accuracy assessment: fundamental principles.
  Remote Sensing of Environment 64, 331-344. https://research.fs.usda.gov/treesearch/28388. The vocabulary for how the
  disagreement cells were picked and labeled.
- **Olofsson, Stehman, Woodcock et al. 2012.** A global land cover validation data set, I. International Journal of
  Remote Sensing 33, 5768-5788. https://research.wur.nl/en/publications/a-global-land-cover-validation-dataset-i-fundamental-design-princ/.
  Reference samples built independently of any one map, so several maps can be compared on them.
- **Foody, Pal, Rocchini et al. 2016.** The sensitivity of mapping methods to reference data quality. ISPRS
  International Journal of Geo-Information 5, 199.
  https://research.aston.ac.uk/en/publications/the-sensitivity-of-mapping-methods-to-reference-data-quality-trai/.
  Mislabeled training data lowers accuracy, most when classes are similar: Kelpwatch errors can look like model errors.
- **Foody 2023.** Challenges in the real world use of classification accuracy metrics. PLoS ONE 18, e0291908.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC10550141. Precision, recall and F1 can be far off when the reference is
  imperfect or the class is rare, as kelp is.
- **Burgert, Ravanbakhsh, Demir 2022.** Label noise in multi-label remote sensing classification. IEEE TGRS.
  https://arxiv.org/abs/2207.13975. Noise in labels made from another product is structured, not random.
- **Wadoux, Heuvelink, de Bruin, Brus 2021.** Spatial cross-validation is not the right way to evaluate map accuracy.
  Ecological Modelling 457, 109692. https://research.wur.nl/en/publications/spatial-cross-validation-is-not-the-right-way-to-evaluate-map-acc/.
  Map accuracy should come from a probability sample, which is what the NAIP census is.
- **Roscher, Russwurm, Gevaert et al. 2024.** Better, Not Just More: Data-Centric Machine Learning for Earth
  Observation. IEEE GRSM. https://arxiv.org/abs/2312.05327. Field-level review for the introduction.
- **Kondylatos, Bountos, Prapas et al. 2025.** Probabilistic Machine Learning for Noisy Labels in Earth Observation.
  arXiv 2504.03478. https://arxiv.org/abs/2504.03478. Whether model uncertainty tracks label noise.

## Spending labels: confidence for efficiency, a design for validity

Added on 2026-11-30 by one web search pass. Zrnic and Candès and Kossen et al. were seen on their proceedings pages;
for Angelopoulos et al. only the arXiv page was seen (the Science page did not load), so check the journal details.

- **Zrnic and Candès 2024.** Active statistical inference. ICML 2024, PMLR 235, 62993-63010.
  https://proceedings.mlr.press/v235/zrnic24a.html. Picks which cells to label by model uncertainty and weights each
  label by its chance of being picked, so the interval stays valid: the closest match to what the label-budget replay
  argues.
- **Kossen, Farquhar, Gal, Rainforth 2021.** Active testing: sample-efficient model evaluation. ICML 2021, PMLR 139,
  5753-5763. https://proceedings.mlr.press/v139/kossen21a.html. Chooses test points to label and removes the bias of
  that choice with importance weights.
- **Angelopoulos, Bates, Fannjiang, Jordan, Zrnic 2023.** Prediction-powered inference. Science 382, 669-674 (journal
  details from a summary). https://arxiv.org/abs/2301.09633. Valid intervals from many model predictions and a small
  random sample of true labels, for any model; better models give tighter intervals.

## Q3: what drives canopy change, and how to test lags

- **Bell and Siegel 2022.** Nutrient availability and senescence spatially structure the dynamics of a foundation
  species. PNAS 119, e2105135118. https://pmc.ncbi.nlm.nih.gov/articles/PMC8740591. In the Santa Barbara Channel,
  canopy above 1 km follows nutrients; below 1 km it follows frond age. SST is a stand-in for nitrate.
- **Castorani, Bell, Walter et al. 2022.** Disturbance and nutrients synchronise kelp forests across scales. Ecology
  Letters 25, 1854-1868. https://pmc.ncbi.nlm.nih.gov/articles/PMC9541195/. Waves and nutrients both drive canopy,
  and nearby coasts share them, so they are not independent tests.
- **Pyper and Peterman 1998.** Comparison of methods to account for autocorrelation in correlation analyses of fish
  data. Canadian Journal of Fisheries and Aquatic Sciences 55, 2127-2140. https://doi.org/10.1139/f98-104. Effective
  sample size against prewhitening; its main conclusion is (from a summary).
- **Rogers-Bennett and Catton 2019.** Marine heat wave and multiple stressors tip bull kelp forest to sea urchin
  barrens. Scientific Reports 9, 15050. https://pmc.ncbi.nlm.nih.gov/articles/PMC6803666. Loss after warming can be
  driven by urchins; the size of the loss is (from a summary).
- **McPherson, Finger, Houskeeper et al. 2021.** Large-scale shift in the structure of a kelp forest ecosystem
  co-occurs with an epizootic and marine heatwave. Communications Biology 4, 298.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC7935997. Grazing and temperature separated with Landsat canopy (from a
  summary).
- **Castorani, Reed, Raimondi et al. 2017.** Fluctuations in population fecundity drive variation in demographic
  connectivity. Proceedings of the Royal Society B. https://pmc.ncbi.nlm.nih.gov/articles/PMC5310032. Recovery depends
  on nearby source populations, not only on the water.
- **Krumhansl, Okamoto, Rassweiler et al. 2016.** Global patterns of kelp forest change over the past half-century.
  PNAS 113, 13785-13790. https://labs.eemb.ucsb.edu/caselle/jennifer/node/411. Trends differ by region (from a
  summary).
- **Wernberg, Bennett, Babcock et al. 2016.** Climate-driven regime shift of a temperate marine ecosystem. Science 353,
  169-172. https://researchportalplus.anu.edu.au/en/publications/climate-driven-regime-shift-of-a-temperate-marine-ecosystem/.
  A heatwave loss that did not come back (from a summary).
- **Smale, Wernberg, Oliver et al. 2019.** Marine heatwaves threaten global biodiversity and the provision of
  ecosystem services. Nature Climate Change 9, 306-312.
  https://pure.uhi.ac.uk/en/publications/marine-heatwaves-threaten-global-biodiversity-and-the-provision-o/. Background
  on heatwaves (from a summary).
- **Eger, Marzinelli, Beas-Luna et al. 2023.** The value of ecosystem services in global marine kelp forests. Nature
  Communications 14, 1894. https://pmc.ncbi.nlm.nih.gov/articles/PMC10113392/. For the introduction: why kelp maps
  matter (the dollar figure is from a summary).

## Leading people, by theme

- **Kelp and its drivers:** Dan Reed (UC Santa Barbara, SBC LTER), Tom Bell (WHOI), Kyle Cavanaugh (UCLA), Max
  Castorani (University of Virginia), Jarrett Byrnes (UMass Boston), Laura Rogers-Bennett (CDFW and UC Davis), Dan
  Smale (Marine Biological Association, Plymouth), Thomas Wernberg (University of Western Australia).
- **Map accuracy and sampling:** Pontus Olofsson and Curtis Woodcock (Boston University), Stephen Stehman (SUNY ESF),
  Giles Foody (University of Nottingham), Devis Tuia (EPFL).
- **Earth observation models:** Favyen Bastani and Henry Herzog (Ai2), Esther Rolf (CU Boulder), Hannah Kerner
  (Arizona State), Konstantin Klemmer (Microsoft Research).

## Important, but not yet opened (check before citing)

- Olofsson, Foody, Herold et al. 2014, Good practices for estimating area and assessing accuracy of land change,
  Remote Sensing of Environment 148, 42-57 (DOI 10.1016/j.rse.2014.02.015). The most cited guide; the pages tried
  returned nothing.
- Foody 2010, accuracy of land cover change with imperfect ground reference data.
- Bretherton et al. 1999, the effective number of degrees of freedom of a time-varying field (Journal of Climate).
- Brzezinski et al. 2013, nitrate on Santa Barbara Channel reefs (Oceanography).
- SBC LTER papers by Rassweiler and by Miller on kelp dynamics, and work by Xiao Xiang Zhu and Marc Russwurm: not found
  in this round.

## Prior work for the novelty claims

Searched on 2026-11-30: about twenty web searches, the arXiv listing of every paper that mentions kelp (30 papers,
http://export.arxiv.org/api/query?search_query=all:kelp), and a reading pass on the closest pages. Semantic Scholar's
API refused the requests (rate limit) and Google Scholar was not searched, so "none found" means none in these searches,
not proof that none exists. Before the write-up says "none", search Google Scholar and the papers citing Kelpwatch (Bell et
al. 2023) and SKeMa.

**(a) An Earth foundation model fine-tuned to map kelp: none found.**
- OlmoEarth's announced tasks (crop mapping, mangrove extent, live fuel moisture) include no kelp (from a summary;
  https://allenai.org/olmoearth). Prithvi has coastal work on mangroves and ponds, not kelp (from a summary;
  https://science.data.nasa.gov/blog/prithvi-foundation-model-coastal-mapping). No kelp use was found for AlphaEarth
  Foundations (https://arxiv.org/abs/2507.22291), Clay (https://clay-foundation.github.io/model) or TESSERA
  (https://dx.doi.org/10.2139/ssrn.6142416).
- Closest: **Stamer et al. 2026**, OceanMAE (https://arxiv.org/abs/2604.08171), an ocean masked autoencoder evaluated on
  marine debris (MADOS, MARIDA) and bathymetry; MARIDA's classes include Sargassum (**Kikaki et al. 2022**, PLOS ONE 17,
  e0262247, https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0262247). No kelp in its abstract.
- Kelp near misses, none a geospatial foundation model: SKeMa (Ghanbari et al. 2026, Sentinel-2, British Columbia;
  compared in `docs/q1_q2b.md`); **Nasios 2025** (https://arxiv.org/abs/2501.14001), Mixed Vision Transformer and
  ConvNeXt on Landsat with crowd labels; arXiv 2211.03937 (https://arxiv.org/abs/2211.03937), transfer from cell and
  everyday-photo pretraining to satellite kelp beds; Segment Anything on drone and underwater kelp images (MBARI student
  report, https://www.mbari.org/wp-content/uploads/Tim_Sananikone.pdf; https://arxiv.org/abs/2608.24594; from summaries).
- Wording: "We found no published study that fine-tunes an Earth observation foundation model to map kelp canopy."

**(b) Kelpwatch as training labels, tested on coasts the model never saw: none found.** Deep-learning kelp maps train on
expert annotations (Marquez et al. 2022, https://www.nature.com/articles/s41598-022-26439-w), crowd labels (Kelp Wanted
2024, https://xultaeculcis.github.io/kelp-wanted-competition/technical-report; Nasios 2025) or their own annotations
(Cavanaugh et al. 2026, Planet). In what was read, Kelpwatch is a data source and a comparison, never the training target.
- Wording: "We found no study that trains a kelp model on Kelpwatch's Landsat canopy data and tests it on unseen coasts."

**(c) Judging a kelp map only where it disagrees with another, by blind labels on aerial images: none found for kelp.**
The general method has a land-cover precedent: Geo-Wiki campaigns collected crowd reference data where global land
cover maps disagree (**Fritz et al. 2017**, Scientific Data, https://pmc.ncbi.nlm.nih.gov/articles/PMC5469313; IIASA's
Geo-Wiki pages; from a summary, the article page blocked automated reading). Kelp maps have been checked against drones
and aerial surveys over whole areas (Cavanaugh et al. 2021 and 2026, in the annotated bibliography), not as a census of
the disagreements, and no kelp study used NAIP.
- Wording: "Checking maps where they disagree is established for land cover (Geo-Wiki); we found no kelp study that does
  it, and none with blind labels on NAIP."

**(d) Does confidence find errors against an independent reference, not just against the training product? The
inheritance is known; this test was not found.** That models pass on the errors of map labels is established (Foody et
al. 2016 and Burgert et al. 2022, above; **Elmes et al. 2020**, Remote Sensing 12, 1034,
https://doi.org/10.3390/rs12061034, a review: training data almost always hold errors, rarely reported). Confident
learning, which flags labels a model confidently contradicts, could not fully find human label noise in remote sensing
scenes (**Peng et al. 2025**, IEEE JSTARS 18, 1500-1514, https://doi.org/10.1109/JSTARS.2024.3502461; from a summary),
and **Kröber, Hoxha and Roscher 2026** (ISPRS Annals, https://arxiv.org/abs/2603.16835) benchmark such methods on
injected noise only. Rey et al. 2025 and SHRUG-FM 2025 (above) study Earth-observation uncertainty; from what was read,
neither compares it with a reference made apart from the training labels.
- Wording: "That models inherit label errors is known; we found no study showing a model's confidence finding its
  disagreements with the training product but not its errors against an independent reference."

**(e) Sentinel-2 and Landsat together in one kelp model: partly done.** **Gendall et al. 2023** (Remote Sensing 15,
1276, https://www.mdpi.com/2072-4292/15/5/1276) combine imagery from 20 sensors, 1973 to 2021, Landsat and Sentinel-2
among them, but classify each image on its own and compare the maps over time (read on the page). Kelpwatch merges
Landsat 5, 7, 8 and 9 by cross-calibration (Bell et al. 2020). A NASA DEVELOP study found NDVI from either sensor could
not separate bull kelp in Puget Sound (from a summary,
https://ntrs.nasa.gov/api/citations/20230005161/downloads/20230005161.pdf). No kelp use of Harmonized Landsat
Sentinel-2 (https://hls.gsfc.nasa.gov) was found.
- Wording: "Kelp has been mapped from many sensors one image at a time (Gendall et al. 2023); we found no model that
  takes Sentinel-2 and Landsat together, and no test of a Landsat gain when the labels are made from Landsat."

Search strings: geospatial foundation model kelp canopy mapping fine-tuned Sentinel-2; OlmoEarth kelp; Prithvi
foundation model kelp; AlphaEarth satellite embeddings kelp forest mapping; Clay foundation model kelp seaweed;
self-supervised pretrained remote sensing model kelp canopy segmentation; Segment Anything Model kelp segmentation; kelp
forest Sentinel-2 vision transformer segmentation 2026; Kelpwatch data used as training labels machine learning; Sentinel-2
Landsat combined kelp canopy detection deep learning Kelpwatch labels; Sentinel-2 giant kelp canopy California deep
learning compared with Landsat Kelpwatch; NAIP aerial imagery kelp canopy validation satellite map disagreement; Geo-Wiki
crowdsourced validation where global land cover maps disagree; deep learning trained on existing land cover map product
inherits label errors; systematic label noise confident learning remote sensing; kelp satellite map uncertainty
validation; multi-satellite kelp canopy mapping Sentinel-2 Landsat 8; Harmonized Landsat Sentinel-2 HLS kelp.
