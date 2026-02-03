"""
gitarchaeology: Extract historical business dynamics from version-controlled databases.

This toolkit mines Git commit histories to reconstruct timestamped entry and exit
events from community-maintained databases, overcoming the survivorship bias
inherent in contemporary business registries.
"""

from .extractor import GitHistoryExtractor, ChangeEvent, ChangeType
from .analyzers import BreweryAnalyzer

__version__ = "0.1.0"
__all__ = ["GitHistoryExtractor", "ChangeEvent", "ChangeType", "BreweryAnalyzer"]
