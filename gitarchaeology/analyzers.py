"""
Domain-specific analyzers built on GitHistoryExtractor.

This module provides pre-configured analyzers for common use cases,
demonstrating how to extend the base extractor for specific databases.

IMPORTANT: Raw Git deletions ≠ business closures. The get_closures() method
now includes validation by default. Set validate=False to get raw events
(useful for debugging, but NOT for analysis).
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from .extractor import ChangeEvent, ChangeType, GitHistoryExtractor
from .validators import ClosureValidator, IndustryBenchmark, ValidationReport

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
        validate: bool = True,
        min_confidence: float = 0.3,
    ) -> Tuple[List[ClosureRecord], Optional[ValidationReport]]:
        """
        Extract brewery closures from commit history.

        By default, applies validation to filter out data artifacts
        (cleanup commits, duplicates, planning records, etc.).

        Args:
            max_commits: Maximum commits to process.
            validate: Apply validation filters (default True). Set False for raw events.
            min_confidence: Minimum confidence threshold for validated closures.

        Returns:
            Tuple of (closure_records, validation_report).
            Report is None if validate=False.
        """
        # Get all events (not just exits) for validation context
        all_events = self.extractor.extract_changes(max_commits)
        exit_events = [
            e for e in all_events
            if e.change_type in (ChangeType.EXIT, ChangeType.STATUS_CHANGE)
        ]

        validation_report = None

        if validate:
            # Set up validator with full context
            validator = ClosureValidator()
            validator.set_all_events(all_events)

            # Add commit messages for cleanup detection
            try:
                commit_messages = self.extractor.get_commit_messages(max_commits)
                validator.set_commit_messages(commit_messages)
            except Exception as e:
                logger.warning(f"Could not retrieve commit messages: {e}")

            # Filter valid closures
            exit_events, validation_report = validator.filter_valid_closures(
                exit_events, min_confidence=min_confidence
            )

            logger.info(
                f"Validation: {validation_report.valid_closures} valid closures "
                f"out of {validation_report.total_events} raw events "
                f"({validation_report.excluded_events} excluded)"
            )

        closures = []
        for event in exit_events:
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
        return closures, validation_report

    def get_benchmark_report(
        self,
        closures: List[ClosureRecord],
    ) -> Dict[str, Any]:
        """
        Compare extracted closures against industry benchmarks.

        Args:
            closures: List of ClosureRecord objects.

        Returns:
            Benchmark validation report with recommendations.
        """
        closures_by_year = {}
        for c in closures:
            year = c.closure_year
            closures_by_year[year] = closures_by_year.get(year, 0) + 1

        return IndustryBenchmark.generate_benchmark_report(closures_by_year)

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

    def generate_data_quality_report(
        self,
        max_commits: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Generate a comprehensive data quality report.

        Compares raw (unvalidated) vs validated closure counts
        and benchmarks against industry data.

        Args:
            max_commits: Maximum commits to process.

        Returns:
            Dict with data quality metrics and recommendations.
        """
        # Get raw closures (no validation)
        raw_closures, _ = self.get_closures(max_commits, validate=False)

        # Get validated closures
        valid_closures, validation_report = self.get_closures(max_commits, validate=True)

        # Benchmark against industry data
        benchmark_report = self.get_benchmark_report(valid_closures)

        report = {
            "summary": {
                "raw_closure_count": len(raw_closures),
                "validated_closure_count": len(valid_closures),
                "exclusion_rate": (
                    (len(raw_closures) - len(valid_closures)) / len(raw_closures)
                    if raw_closures else 0
                ),
            },
            "validation": validation_report.__dict__ if validation_report else None,
            "benchmark": benchmark_report,
            "data_quality_score": self._calculate_quality_score(
                len(raw_closures),
                len(valid_closures),
                benchmark_report,
            ),
        }

        return report

    def _calculate_quality_score(
        self,
        raw_count: int,
        valid_count: int,
        benchmark: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Calculate overall data quality score."""
        # Base score starts at 100
        score = 100

        # Penalize for high exclusion rate
        exclusion_rate = (raw_count - valid_count) / raw_count if raw_count > 0 else 0
        if exclusion_rate > 0.5:
            score -= 30
        elif exclusion_rate > 0.3:
            score -= 15

        # Penalize if benchmark validation failed
        if not benchmark.get("overall_valid", True):
            score -= 25

        # Determine rating
        if score >= 80:
            rating = "good"
        elif score >= 60:
            rating = "acceptable"
        else:
            rating = "needs_review"

        return {
            "score": score,
            "rating": rating,
            "factors": {
                "exclusion_rate": exclusion_rate,
                "benchmark_valid": benchmark.get("overall_valid", True),
            },
        }
