# gitarchaeology

[![JOSS](https://joss.theoj.org/papers/10.21105/joss.XXXXX/status.svg)](https://joss.theoj.org/papers/10.21105/joss.XXXXX)
[![Tests](https://github.com/grantglass/gitarchaeology/actions/workflows/tests.yml/badge.svg)](https://github.com/grantglass/gitarchaeology/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Reconstruct historical business dynamics from version-controlled databases.**

`gitarchaeology` is a Python toolkit that mines Git commit histories to extract timestamped entry and exit events from community-maintained databases. It overcomes the survivorship bias inherent in contemporary business registries, which list only currently operating establishments.

> ⚠️ **Important**: Git deletions ≠ business closures. Community databases include data cleanup commits, duplicate removal, and "planning" records that never represented operating businesses. **Always use the validation framework** to filter artifacts before analysis.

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
4. **Validate** to distinguish true closures from data artifacts
5. **Benchmark** against industry statistics for quality assurance
6. **Export** structured datasets with temporal information and confidence scores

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

### Open Brewery Database Example (Recommended)

```python
from gitarchaeology import BreweryAnalyzer

# Pre-configured for Open Brewery DB with validation
analyzer = BreweryAnalyzer("/data/openbrewerydb")
analyzer.clone_if_needed()

# Extract VALIDATED closures (filters out data artifacts)
closures, report = analyzer.get_closures(validate=True)
df = analyzer.to_dataframe(closures)

print(f"Found {len(closures)} validated brewery closures")
print(f"Excluded {report.excluded_events} data artifacts")

# Benchmark against industry data
benchmark = analyzer.get_benchmark_report(closures)
print(f"Data quality: {benchmark['data_quality_score']['rating']}")
```

### Generic Usage

```python
from gitarchaeology import GitHistoryExtractor, ClosureValidator

# Initialize with any Git repository
extractor = GitHistoryExtractor("/path/to/repo")
extractor.clone_repository("https://github.com/example/database.git")

# Configure for your database structure
extractor.set_target_file("data/records.csv")
extractor.set_id_column("id")
extractor.set_status_tracking("status", closed_values={"closed", "inactive"})

# Extract all changes (for validation context)
all_events = extractor.extract_changes()

# Validate exits
validator = ClosureValidator()
validator.set_all_events(all_events)
validator.set_commit_messages(extractor.get_commit_messages())

exit_events = [e for e in all_events if e.change_type.name in ("EXIT", "STATUS_CHANGE")]
valid_closures, report = validator.filter_valid_closures(exit_events)

print(f"Raw exits: {len(exit_events)}, Valid closures: {len(valid_closures)}")
```

## Validation Framework

Raw Git deletions include many false positives:

| Source | Example | Impact |
|--------|---------|--------|
| Data cleanup | Whitespace fixes, format changes | IDs change → false exits |
| Duplicates | Same business with 2 entries | Consolidated → false exit |
| Planning records | "Coming soon" breweries | Removed when cancelled |
| File restructuring | Data moved between files | Appears as exit + entry |
| Bulk commits | Automated "workflow maintain" | Hundreds of phantom events |

The `ClosureValidator` applies heuristics to filter these:

- **Reappearance detection**: Records returning within 1 year are excluded
- **Minimum lifespan**: Must exist 30+ days to count as closure
- **Planning status**: Records with "planning" status excluded
- **Bulk commit detection**: Commits with 50+ deletions flagged
- **Commit message analysis**: "cleanup", "workflow maintain" patterns detected

Each event receives a **confidence score** (0.0-1.0) for tuning precision/recall.

## Data Quality Report

```python
# Generate comprehensive quality assessment
report = analyzer.generate_data_quality_report()

print(f"Raw closures: {report['summary']['raw_closure_count']}")
print(f"After validation: {report['summary']['validated_closure_count']}")
print(f"Exclusion rate: {report['summary']['exclusion_rate']:.1%}")
print(f"Quality score: {report['data_quality_score']['score']}/100")
```

## Features

- **Flexible parsing**: Built-in CSV and JSON parsers, or provide your own
- **Status tracking**: Detect records marked as "closed" without deletion
- **Validation framework**: Filter data artifacts with configurable heuristics
- **Industry benchmarking**: Compare against Brewers Association statistics
- **Temporal queries**: Retrieve database state at any historical date
- **Pre-built analyzers**: Ready-to-use configurations for common databases
- **Pandas integration**: Export directly to DataFrames for analysis

## Documentation

- [API Reference](docs/api.md)
- [Tutorial: Building a Custom Analyzer](docs/custom_analyzer.md)
- [Validation Best Practices](docs/validation.md)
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
