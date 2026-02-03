---
title: 'gitarchaeology: Reconstructing Business Dynamics from Version-Controlled Databases'
tags:
  - Python
  - version control
  - Git
  - business dynamics
  - data extraction
  - survivorship bias
authors:
  - name: Grant Glass
    orcid: 0000-0000-0000-0000
    affiliation: "1, 2, 3"
affiliations:
  - name: NetApp
    index: 1
  - name: North Carolina State University
    index: 2
  - name: University of North Carolina at Chapel Hill, School of Data Science and Society
    index: 3
date: 2 February 2026
bibliography: paper.bib
---

# Summary

`gitarchaeology` is a Python toolkit for extracting historical business dynamics from version-controlled databases. Contemporary business registries suffer from survivorship bias: they list currently operating establishments but provide no record of closures. When community-maintained databases are hosted on platforms like GitHub, their complete history is preserved in the version control system. `gitarchaeology` exploits this property, mining Git commit histories to reconstruct timestamped closure events that would otherwise be unrecoverable.

The toolkit provides modular components for:

- Cloning repositories and traversing commit histories
- Computing differences between consecutive database versions
- Classifying changes as entries, exits, or status modifications
- Timestamping events to commit metadata
- Exporting structured datasets with temporal information

# Statement of Need

Researchers studying business dynamics face a fundamental data problem. Government registries (e.g., County Business Patterns) report establishment counts but not closure events. Commercial databases (e.g., Dun & Bradstreet) are expensive and exhibit their own survivorship issues. Crowdsourced databases like OpenStreetMap and the Open Brewery Database provide rich geographic detail but their APIs return only current state—businesses that have closed are simply absent.

This creates a systematic blind spot. Studies of commercial amenity effects on neighborhoods typically examine only amenity arrival [@nilsson2019; @song2004]. The implicit assumption is that commercial presence represents durable neighborhood improvement. Testing this assumption requires data on business departures, which existing sources cannot provide.

`gitarchaeology` solves this problem for any database maintained via Git version control. The Open Brewery Database, for example, is a community-maintained repository of 8,000+ breweries hosted on GitHub. When contributors remove entries (because establishments closed), these deletions are preserved in commit history with precise timestamps. By traversing this history programmatically, researchers can reconstruct the complete temporal record of entries and exits.

The methodology is generalizable. Any Git-hosted database—restaurants, retail establishments, community organizations—can be mined using the same approach. The toolkit abstracts the version control operations, allowing researchers to focus on domain-specific classification logic.

I used `gitarchaeology` to extract 15,936 brewery closures from the Open Brewery Database (2020–2025), enabling the first large-scale analysis of commercial anchor loss effects on housing markets [@glass2026]. The dataset revealed that closures concentrated in 2020 (reflecting COVID-19 impacts) and continued at elevated rates through 2025.

# Related Work

`gitarchaeology` complements existing tools in the Python geospatial ecosystem. OSMnx [@boeing2017] enables network-based accessibility analysis; `gitarchaeology` provides the temporal business data that such analyses require. PySAL [@rey2010] offers spatial econometric methods; `gitarchaeology` generates the panel datasets those methods consume.

The approach differs from web scraping tools (e.g., Scrapy, BeautifulSoup) in that it recovers historical states rather than current snapshots. It differs from business data APIs in that it captures exits, not just entries. The closest methodological precedent is software repository mining [@kalliamvakou2014], but applied to data repositories rather than codebases.

# Acknowledgements

I thank the Open Brewery Database contributors for maintaining the repository that enabled this research.

# References

See paper.bib