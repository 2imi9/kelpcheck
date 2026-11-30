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
