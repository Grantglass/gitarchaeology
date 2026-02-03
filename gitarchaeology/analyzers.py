"""
Domain-specific analyzers built on GitHistoryExtractor.

This module provides pre-configured analyzers for common use cases,
demonstrating how to extend the base extractor for specific databases.
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional

import pandas as pd

from .extractor import ChangeEvent, ChangeType, GitHistoryExtractor

logger = logging.getLogger(__name__)


@dataclass
class ClosureRecord:
    """Structured closure record for analysis."""

    record_id: str
    name: str
    city: str
    state: str
    closure_date: datetime
    closure_year: int
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class BreweryAnalyzer:
    """
    Pre-configured analyzer for the Open Brewery Database.

    This class demonstrates how to use GitHistoryExtractor for a specific
    domain. It handles the Open Brewery DB's CSV format and provides
    brewery-specific output formats.

    Example:
        >>> analyzer = BreweryAnalyzer("/path/to/openbrewerydb")
        >>> analyzer.clone_if_needed()
        >>> closures = analyzer.get_closures()
        >>> df = analyzer.to_dataframe(closures)
    """

    REPO_URL = "https://github.com/openbrewerydb/openbrewerydb.git"
    DATA_FILE = "breweries.csv"

    def __init__(self, repo_path: str):
        """
        Initialize the brewery analyzer.

        Args:
            repo_path: Local path for the cloned repository.
        """
        self.extractor = GitHistoryExtractor(repo_path)
        self.extractor.set_target_file(self.DATA_FILE)
        self.extractor.set_id_column("id")
        self.extractor.set_status_tracking("brewery_type", {"closed"})

    def clone_if_needed(self) -> None:
        """Clone the Open Brewery DB if not already present."""
        self.extractor.clone_repository(self.REPO_URL)

    def get_closures(
        self,
        max_commits: Optional[int] = None,
    ) -> List[ClosureRecord]:
        """
        Extract brewery closures from commit history.

        Args:
            max_commits: Maximum commits to process.

        Returns:
            List of ClosureRecord objects.
        """
        events = self.extractor.extract_exits_only(max_commits)
        closures = []

        for event in events:
            # Get brewery details from before state (for deletions) or after state (for status changes)
            state = event.before_state or event.after_state or {}

            try:
                lat = float(state.get("latitude", 0)) if state.get("latitude") else None
                lon = float(state.get("longitude", 0)) if state.get("longitude") else None
            except (ValueError, TypeError):
                lat, lon = None, None

            closures.append(
                ClosureRecord(
                    record_id=event.record_id,
                    name=state.get("name", "Unknown"),
                    city=state.get("city", ""),
                    state=state.get("state", ""),
                    closure_date=event.timestamp,
                    closure_year=event.timestamp.year,
                    latitude=lat,
                    longitude=lon,
                )
            )

        logger.info(f"Extracted {len(closures)} brewery closures")
        return closures

    def to_dataframe(self, closures: List[ClosureRecord]) -> pd.DataFrame:
        """
        Convert closure records to a pandas DataFrame.

        Args:
            closures: List of ClosureRecord objects.

        Returns:
            DataFrame suitable for analysis.
        """
        records = [
            {
                "brewery_id": c.record_id,
                "name": c.name,
                "city": c.city,
                "state": c.state,
                "closure_date": c.closure_date.date(),
                "closure_year": c.closure_year,
                "latitude": c.latitude,
                "longitude": c.longitude,
            }
            for c in closures
        ]
        return pd.DataFrame(records)

    def get_counts_over_time(
        self,
        max_commits: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        Get active/closed brewery counts over time.

        Args:
            max_commits: Maximum commits to process.

        Returns:
            DataFrame with date, active_count, closed_count columns.
        """
        counts = []

        for commit, commit_time in self.extractor.iter_commits_for_file(max_commits):
            content = self.extractor.get_file_at_commit(commit, self.DATA_FILE)
            if not content:
                continue

            records = self.extractor._parser(content)
            active = sum(
                1 for r in records.values()
                if r.get("brewery_type", "").lower() != "closed"
            )
            closed = sum(
                1 for r in records.values()
                if r.get("brewery_type", "").lower() == "closed"
            )

            counts.append(
                {
                    "date": commit_time.date(),
                    "year": commit_time.year,
                    "month": commit_time.month,
                    "active_breweries": active,
                    "closed_breweries": closed,
                    "total": len(records),
                }
            )

        df = pd.DataFrame(counts).sort_values("date")
        return df

    def aggregate_by_state(
        self,
        closures: List[ClosureRecord],
    ) -> pd.DataFrame:
        """
        Aggregate closures by state.

        Args:
            closures: List of ClosureRecord objects.

        Returns:
            DataFrame with state-level closure counts.
        """
        df = self.to_dataframe(closures)
        return (
            df.groupby("state")
            .agg(
                closure_count=("brewery_id", "count"),
                first_closure=("closure_date", "min"),
                last_closure=("closure_date", "max"),
            )
            .reset_index()
            .sort_values("closure_count", ascending=False)
        )

    def aggregate_by_year(
        self,
        closures: List[ClosureRecord],
    ) -> pd.DataFrame:
        """
        Aggregate closures by year.

        Args:
            closures: List of ClosureRecord objects.

        Returns:
            DataFrame with yearly closure counts.
        """
        df = self.to_dataframe(closures)
        return (
            df.groupby("closure_year")
            .agg(closure_count=("brewery_id", "count"))
            .reset_index()
            .sort_values("closure_year")
        )
