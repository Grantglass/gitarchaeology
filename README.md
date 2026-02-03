# gitarchaeology

[![JOSS](https://joss.theoj.org/papers/10.21105/joss.XXXXX/status.svg)](https://joss.theoj.org/papers/10.21105/joss.XXXXX)
[![Tests](https://github.com/grantglass/gitarchaeology/actions/workflows/tests.yml/badge.svg)](https://github.com/grantglass/gitarchaeology/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Reconstruct historical business dynamics from version-controlled databases.**

`gitarchaeology` is a Python toolkit that mines Git commit histories to extract timestamped entry and exit events from community-maintained databases. It overcomes the survivorship bias inherent in contemporary business registries, which list only currently operating establishments.

## The Problem

Business registries (County Business Patterns, Dun & Bradstreet, crowdsourced databases) share a common limitation: they report current state only. When a business closes, it simply disappears from the registry—no record of closure remains.

This creates a blind spot for researchers studying business dynamics:
- **Amenity studies** can only examine arrivals, not departures
- **Economic impact research** cannot link closures to neighborhood outcomes
- **Longitudinal analysis** is impossible without historical snapshots

## The Solution

When databases are maintained via Git version control, their complete history is preserved. Every addition, modification, and deletion is recorded with a precise timestamp. `gitarchaeology` exploits this property:

1. **Clone** any Git-hosted database repository
2. **Traverse** the commit history
3. **Detect** when records were added, modified, or removed
4. **Export** structured datasets with temporal information

## Installation

```bash
pip install gitarchaeology
```

Or install from source:

```bash
git clone https://github.com/grantglass/gitarchaeology.git
cd gitarchaeology
pip install -e .
```

## Quick Start

### Generic Usage

```python
from gitarchaeology import GitHistoryExtractor

# Initialize with any Git repository
extractor = GitHistoryExtractor("/path/to/repo")
extractor.clone_repository("https://github.com/example/database.git")

# Configure for your database structure
extractor.set_target_file("data/records.csv")
extractor.set_id_column("id")
extractor.set_status_tracking("status", closed_values={"closed", "inactive"})

# Extract all changes
events = extractor.extract_changes()

# Filter to exits only
exits = extractor.extract_exits_only()
```

### Open Brewery Database Example

```python
from gitarchaeology import BreweryAnalyzer

# Pre-configured for Open Brewery DB
analyzer = BreweryAnalyzer("/data/openbrewerydb")
analyzer.clone_if_needed()

# Extract closures
closures = analyzer.get_closures()
df = analyzer.to_dataframe(closures)

print(f"Found {len(closures)} brewery closures")
print(df.groupby("closure_year").size())
```

## Features

- **Flexible parsing**: Built-in CSV and JSON parsers, or provide your own
- **Status tracking**: Detect records marked as "closed" without deletion
- **Temporal queries**: Retrieve database state at any historical date
- **Pre-built analyzers**: Ready-to-use configurations for common databases
- **Pandas integration**: Export directly to DataFrames for analysis

## Documentation

- [API Reference](docs/api.md)
- [Tutorial: Building a Custom Analyzer](docs/custom_analyzer.md)
- [Example: Brewery Closure Analysis](examples/brewery_analysis.ipynb)

## Use Cases

`gitarchaeology` was developed for urban economics research but applies to any domain:

- **Restaurants**: Track closures from OpenStreetMap or Yelp data
- **Retail**: Monitor store openings/closings in community databases
- **Nonprofits**: Study organizational dynamics from IRS 990 repositories
- **Open source**: Analyze project abandonment patterns

## Citation

If you use `gitarchaeology` in your research, please cite:

```bibtex
@article{glass2026gitarchaeology,
  title = {gitarchaeology: Reconstructing Business Dynamics from Version-Controlled Databases},
  author = {Glass, Grant},
  journal = {Journal of Open Source Software},
  year = {2026},
  doi = {10.21105/joss.XXXXX}
}
```

## Related Work

- [OSMnx](https://github.com/gboeing/osmnx): Network analysis for OpenStreetMap
- [PySAL](https://github.com/pysal/pysal): Spatial analysis library
- [GitPython](https://github.com/gitpython-developers/GitPython): Git operations in Python

## License

MIT License. See [LICENSE](LICENSE) for details.

## Contributing

Contributions welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.
