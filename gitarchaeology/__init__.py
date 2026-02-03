"""
gitarchaeology: Extract historical business dynamics from version-controlled databases.

This toolkit mines Git commit histories to reconstruct timestamped entry and exit
events from community-maintained databases, overcoming the survivorship bias
inherent in contemporary business registries.

IMPORTANT: Raw Git deletions ≠ business closures. Use the validators module to
filter out data artifacts (cleanup commits, duplicates, planning records, etc.)
before analysis.
"""

from .extractor import GitHistoryExtractor, ChangeEvent, ChangeType
from .analyzers import BreweryAnalyzer
from .validators import ClosureValidator, ValidationResult, ValidationReport, IndustryBenchmark

__version__ = "0.2.0"
__all__ = [
    "GitHistoryExtractor",
    "ChangeEvent",
    "ChangeType",
    "BreweryAnalyzer",
    "ClosureValidator",
    "ValidationResult",
    "ValidationReport",
    "IndustryBenchmark",
]
