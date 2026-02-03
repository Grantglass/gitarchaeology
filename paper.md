---
title: 'gitarchaeology: Reconstructing Business Dynamics from Version-Controlled Databases'
tags:
  - Python
  - version control
  - Git
  - business dynamics
  - data extraction
  - survivorship bias
  - data validation
authors:
  - name: Grant Glass
    orcid: 0000-0001-XXXX-XXXX  # TODO: Replace with your actual ORCID
    affiliation: "1, 2, 3"
affiliations:
  - name: NetApp
    index: 1
  - name: North Carolina State University
    index: 2
  - name: University of North Carolina at Chapel Hill, School of Data Science and Society
    index: 3
date: 3 February 2026
bibliography: paper.bib
---

# Summary

`gitarchaeology` is a Python toolkit for extracting historical business dynamics from version-controlled databases. Contemporary business registries suffer from survivorship bias: they list currently operating establishments but provide no record of closures. When community-maintained databases are hosted on platforms like GitHub, their complete history is preserved in the version control system. `gitarchaeology` exploits this property, mining Git commit histories to reconstruct timestamped closure events that would otherwise be unrecoverable.

A critical insight driving this software is that **Git deletions are not equivalent to business closures**. Community databases undergo continuous maintenance—duplicate removal, data quality fixes, format migrations, and cleanup of never-opened "planning" records. The toolkit includes a validation framework that distinguishes true business failures from data artifacts, enabling researchers to produce reliable estimates that align with industry benchmarks.

The toolkit provides modular components for:

- Cloning repositories and traversing commit histories
- Computing differences between consecutive database versions
- Classifying changes as entries, exits, or status modifications
- **Validating closures against multiple heuristics (reappearance, lifespan, bulk commits)**
- **Benchmarking against industry statistics (e.g., Brewers Association data)**
- Exporting structured datasets with temporal information and confidence scores

# Statement of Need

Researchers studying business dynamics face a fundamental data problem. Government registries (e.g., County Business Patterns) report establishment counts but not closure events. Commercial databases (e.g., Dun & Bradstreet) are expensive and exhibit their own survivorship issues. Crowdsourced databases like OpenStreetMap and the Open Brewery Database provide rich geographic detail but their APIs return only current state—businesses that have closed are simply absent.

This creates a systematic blind spot. Studies of commercial amenity effects on neighborhoods typically examine only amenity arrival [@nilsson2019; @song2004]. The implicit assumption is that commercial presence represents durable neighborhood improvement. Testing this assumption requires data on business departures, which existing sources cannot provide.

`gitarchaeology` solves this problem for any database maintained via Git version control. The Open Brewery Database, for example, is a community-maintained repository of 8,000+ breweries hosted on GitHub. When contributors remove entries (because establishments closed), these deletions are preserved in commit history with precise timestamps. By traversing this history programmatically, researchers can reconstruct the temporal record of entries and exits.

However, raw Git deletions require careful validation. Our analysis of the Open Brewery Database revealed that naive extraction produces closure counts far exceeding industry benchmarks—a result of data cleanup commits, duplicate removal, and "planning" records that never represented operating businesses. The validation framework addresses this gap, filtering artifacts to produce estimates consistent with Brewers Association statistics (~300-500 closures annually).

# State of the Field

Existing approaches to business dynamics research fall into three categories:

**Administrative data sources** such as the Census Bureau's Business Dynamics Statistics and County Business Patterns provide establishment counts but aggregate to geographic units without individual business tracking. Researchers cannot identify which specific businesses closed.

**Commercial data providers** like Dun & Bradstreet, Infogroup, and similar services offer establishment-level data but at significant cost, with coverage gaps, and with their own survivorship issues since vendors have limited incentive to maintain records of defunct businesses.

**Crowdsourced geographic databases** including OpenStreetMap, Yelp, and domain-specific registries (Open Brewery Database, OpenCorporates) provide rich detail but only current snapshots. These sources are increasingly used in urban research [@boeing2017] but cannot support longitudinal analysis.

`gitarchaeology` introduces a fourth approach: **version control archaeology**. When crowdsourced databases use Git for collaboration, their complete edit history becomes a research resource. This approach has precedent in software engineering research [@kalliamvakou2014] but has not been applied to business dynamics. The key methodological contribution is recognizing that Git's diff mechanism, combined with appropriate validation, can recover the temporal dimension that crowdsourced data otherwise lacks.

# Software Design

The toolkit follows a modular architecture with three primary components:

## Core Extraction Layer (`extractor.py`)

The `GitHistoryExtractor` class provides low-level operations for traversing Git history:

```python
from gitarchaeology import GitHistoryExtractor

extractor = GitHistoryExtractor("/path/to/repo")
extractor.set_target_file("data.csv")
extractor.set_id_column("id")
events = extractor.extract_changes()
```

The extractor supports multiple data formats (CSV, JSON) via pluggable parsers and tracks four change types: ENTRY (new records), EXIT (deletions), STATUS_CHANGE (e.g., marked as "closed"), and MODIFICATION.

## Validation Layer (`validators.py`)

The `ClosureValidator` class implements heuristics to distinguish true closures from data artifacts:

- **Reappearance detection**: Records that reappear within one year are excluded
- **Minimum lifespan**: Records existing less than 30 days are excluded
- **Planning status filtering**: Records with "planning" or "proposed" status are excluded
- **Bulk commit detection**: Commits with >50 deletions are flagged as likely cleanup
- **Commit message analysis**: Regex patterns identify "workflow maintain," "cleanup," etc.

Each event receives a confidence score (0.0-1.0) enabling researchers to tune the precision-recall tradeoff.

## Domain Analyzers (`analyzers.py`)

Pre-configured analyzers demonstrate extension for specific databases. The `BreweryAnalyzer` wraps extraction and validation for the Open Brewery Database:

```python
from gitarchaeology import BreweryAnalyzer

analyzer = BreweryAnalyzer("/path/to/openbrewerydb")
analyzer.clone_if_needed()
closures, report = analyzer.get_closures(validate=True)
benchmark = analyzer.get_benchmark_report(closures)
```

The design enables researchers to create similar analyzers for other domains (restaurants, retail, nonprofits) by subclassing and configuring field mappings.

# Research Impact Statement

`gitarchaeology` enables research that was previously impossible due to data limitations. Potential applications include:

- **Neighborhood effects studies**: Measuring how business departures affect housing values, crime rates, and social cohesion
- **Economic geography**: Mapping spatial patterns of business failure across regions and time
- **Policy evaluation**: Assessing whether interventions (tax incentives, zoning changes) affect business survival
- **Public health**: Tracking food environment changes as grocery stores and restaurants close

The validation framework is essential for credible research. Our benchmarking against Brewers Association data demonstrates that unvalidated extraction produces estimates 10-40x higher than industry reality. By filtering data artifacts, the toolkit produces estimates suitable for peer-reviewed research.

# AI Usage Disclosure

This software was developed with assistance from Claude (Anthropic). AI assistance was used for:

- Code review and debugging
- Documentation drafting
- Identifying edge cases in validation logic

All code was reviewed, tested, and validated by the author. The research design, validation framework methodology, and domain expertise are the author's original contributions.

# Acknowledgements

I thank the Open Brewery Database contributors for maintaining the repository that enabled this research. I also thank the Brewers Association for making industry statistics publicly available, which enabled validation of the methodology.

# References
