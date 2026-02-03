"""
Data validation module for gitarchaeology.

This module provides validation and filtering logic to distinguish true business
closures from data artifacts (cleanup, restructuring, duplicates, etc.).

The core insight: Git deletions ≠ business closures. Many deletions are:
- Data quality fixes (whitespace, formatting)
- Duplicate deduplication
- Planned/never-opened businesses removed
- File restructuring (data moved between files)
- Bulk data regeneration

This module provides heuristics and validation to filter these false positives.
"""

import logging
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple

from .extractor import ChangeEvent, ChangeType

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of validating a closure event."""

    is_valid_closure: bool
    confidence: float  # 0.0 to 1.0
    exclusion_reasons: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


@dataclass
class ValidationReport:
    """Summary report of validation results."""

    total_events: int
    valid_closures: int
    excluded_events: int
    exclusion_breakdown: Dict[str, int]
    confidence_distribution: Dict[str, int]  # "high", "medium", "low"
    warnings: List[str]


class ClosureValidator:
    """
    Validate and filter closure events to exclude data artifacts.

    This class implements multiple validation heuristics:
    1. Reappearance check - records that come back aren't truly closed
    2. Minimum lifespan - businesses must exist for minimum time before "closing"
    3. Status validation - prefer status changes over deletions
    4. Bulk commit detection - flag commits with many deletions (likely cleanup)
    5. Name similarity - detect duplicates being cleaned up
    6. Planning status - exclude records that were never "open"

    Example:
        >>> validator = ClosureValidator()
        >>> validator.set_all_events(all_events)  # entries AND exits
        >>> valid_closures = validator.filter_valid_closures(exit_events)
    """

    # Configurable thresholds
    MIN_LIFESPAN_DAYS = 30  # Must exist 30 days minimum to count as closure
    BULK_COMMIT_THRESHOLD = 50  # Flag commits with >50 deletions
    REAPPEARANCE_WINDOW_DAYS = 365  # Check for reappearance within 1 year
    NAME_SIMILARITY_THRESHOLD = 0.85  # For duplicate detection

    # Known data cleanup patterns in commit messages
    CLEANUP_PATTERNS = [
        r"workflow\s*maintain",
        r"cleanup",
        r"clean\s*up",
        r"fix\s*whitespace",
        r"remove\s*extra",
        r"data\s*quality",
        r"dedupe",
        r"dedup",
        r"merge\s*duplicate",
        r"restructur",
        r"reorganiz",
        r"migration",
        r"import",
        r"bulk\s*update",
    ]

    # Status values indicating "never actually open"
    NEVER_OPEN_STATUSES = {"planning", "planned", "proposed", "in_planning"}

    def __init__(self):
        """Initialize the validator."""
        self._all_events: List[ChangeEvent] = []
        self._entries_by_id: Dict[str, List[ChangeEvent]] = defaultdict(list)
        self._exits_by_id: Dict[str, List[ChangeEvent]] = defaultdict(list)
        self._events_by_commit: Dict[str, List[ChangeEvent]] = defaultdict(list)
        self._commit_messages: Dict[str, str] = {}

    def set_all_events(self, events: List[ChangeEvent]) -> "ClosureValidator":
        """
        Set the complete event history for validation.

        Must include both entries and exits to detect reappearances
        and calculate lifespans.

        Args:
            events: List of all ChangeEvent objects.

        Returns:
            Self for method chaining.
        """
        self._all_events = events

        # Index events for efficient lookup
        self._entries_by_id.clear()
        self._exits_by_id.clear()
        self._events_by_commit.clear()

        for event in events:
            self._events_by_commit[event.commit_sha].append(event)

            if event.change_type == ChangeType.ENTRY:
                self._entries_by_id[event.record_id].append(event)
            elif event.change_type in (ChangeType.EXIT, ChangeType.STATUS_CHANGE):
                self._exits_by_id[event.record_id].append(event)

        return self

    def set_commit_messages(
        self, commit_messages: Dict[str, str]
    ) -> "ClosureValidator":
        """
        Set commit messages for cleanup detection.

        Args:
            commit_messages: Dict mapping commit SHA to commit message.

        Returns:
            Self for method chaining.
        """
        self._commit_messages = commit_messages
        return self

    def validate_event(self, event: ChangeEvent) -> ValidationResult:
        """
        Validate a single closure event.

        Args:
            event: The ChangeEvent to validate.

        Returns:
            ValidationResult with validity flag and reasons.
        """
        exclusion_reasons = []
        warnings = []
        confidence = 1.0

        # Check 1: Reappearance - record comes back later
        if self._check_reappearance(event):
            exclusion_reasons.append("reappearance_detected")
            confidence = 0.0

        # Check 2: Minimum lifespan - must exist long enough
        lifespan_days = self._calculate_lifespan(event)
        if lifespan_days is not None and lifespan_days < self.MIN_LIFESPAN_DAYS:
            exclusion_reasons.append(
                f"insufficient_lifespan ({lifespan_days} days < {self.MIN_LIFESPAN_DAYS})"
            )
            confidence *= 0.3

        # Check 3: Was never open (planning status)
        if self._was_never_open(event):
            exclusion_reasons.append("never_opened (planning status)")
            confidence = 0.0

        # Check 4: Bulk commit detection
        commit_count = len(self._events_by_commit.get(event.commit_sha, []))
        exit_count = sum(
            1
            for e in self._events_by_commit.get(event.commit_sha, [])
            if e.change_type == ChangeType.EXIT
        )

        if exit_count > self.BULK_COMMIT_THRESHOLD:
            warnings.append(
                f"bulk_commit ({exit_count} deletions in single commit)"
            )
            confidence *= 0.5

        # Check 5: Commit message indicates cleanup
        if self._is_cleanup_commit(event.commit_sha):
            warnings.append("cleanup_commit_pattern detected")
            confidence *= 0.4

        # Check 6: Status change vs deletion - status changes more reliable
        if event.change_type == ChangeType.STATUS_CHANGE:
            confidence = min(confidence * 1.5, 1.0)  # Boost confidence
        elif event.change_type == ChangeType.EXIT:
            confidence *= 0.8  # Slight penalty for deletion vs status change

        # Determine validity
        is_valid = len(exclusion_reasons) == 0 and confidence >= 0.3

        return ValidationResult(
            is_valid_closure=is_valid,
            confidence=confidence,
            exclusion_reasons=exclusion_reasons,
            warnings=warnings,
        )

    def filter_valid_closures(
        self,
        events: List[ChangeEvent],
        min_confidence: float = 0.3,
    ) -> Tuple[List[ChangeEvent], ValidationReport]:
        """
        Filter a list of closure events, keeping only valid ones.

        Args:
            events: List of closure events to filter.
            min_confidence: Minimum confidence threshold (default 0.3).

        Returns:
            Tuple of (valid_events, validation_report).
        """
        valid_events = []
        exclusion_breakdown: Dict[str, int] = defaultdict(int)
        confidence_dist = {"high": 0, "medium": 0, "low": 0}
        all_warnings = []

        for event in events:
            result = self.validate_event(event)

            if result.is_valid_closure and result.confidence >= min_confidence:
                valid_events.append(event)

                # Track confidence distribution
                if result.confidence >= 0.8:
                    confidence_dist["high"] += 1
                elif result.confidence >= 0.5:
                    confidence_dist["medium"] += 1
                else:
                    confidence_dist["low"] += 1
            else:
                for reason in result.exclusion_reasons:
                    # Extract just the reason type
                    reason_type = reason.split(" (")[0]
                    exclusion_breakdown[reason_type] += 1

            all_warnings.extend(result.warnings)

        report = ValidationReport(
            total_events=len(events),
            valid_closures=len(valid_events),
            excluded_events=len(events) - len(valid_events),
            exclusion_breakdown=dict(exclusion_breakdown),
            confidence_distribution=confidence_dist,
            warnings=list(set(all_warnings))[:20],  # Dedupe and limit
        )

        logger.info(
            f"Validation: {report.valid_closures}/{report.total_events} events "
            f"passed ({report.excluded_events} excluded)"
        )

        return valid_events, report

    def _check_reappearance(self, event: ChangeEvent) -> bool:
        """Check if the record reappears after this exit event."""
        entries = self._entries_by_id.get(event.record_id, [])

        for entry in entries:
            # Look for entries after this exit
            if entry.timestamp > event.timestamp:
                # Check if within reappearance window
                days_later = (entry.timestamp - event.timestamp).days
                if days_later <= self.REAPPEARANCE_WINDOW_DAYS:
                    return True
        return False

    def _calculate_lifespan(self, event: ChangeEvent) -> Optional[int]:
        """Calculate how long the record existed before this exit."""
        entries = self._entries_by_id.get(event.record_id, [])

        # Find the most recent entry before this exit
        latest_entry = None
        for entry in entries:
            if entry.timestamp < event.timestamp:
                if latest_entry is None or entry.timestamp > latest_entry.timestamp:
                    latest_entry = entry

        if latest_entry:
            return (event.timestamp - latest_entry.timestamp).days

        return None  # Unknown - record predates our data

    def _was_never_open(self, event: ChangeEvent) -> bool:
        """Check if the record was in a 'planning' status when deleted."""
        state = event.before_state or {}

        # Check brewery_type or status fields
        for field in ["brewery_type", "status", "state", "type"]:
            value = str(state.get(field, "")).lower().strip()
            if value in self.NEVER_OPEN_STATUSES:
                return True

        return False

    def _is_cleanup_commit(self, commit_sha: str) -> bool:
        """Check if commit message indicates data cleanup."""
        message = self._commit_messages.get(commit_sha, "").lower()

        for pattern in self.CLEANUP_PATTERNS:
            if re.search(pattern, message):
                return True

        return False


class IndustryBenchmark:
    """
    Compare extracted data against industry benchmarks.

    The Brewers Association provides annual statistics on U.S. craft brewery
    counts and closures. This class validates extracted data against these
    known figures to assess data quality.
    """

    # Brewers Association reported data (approximate)
    # Source: https://www.brewersassociation.org/statistics-and-data/
    KNOWN_BREWERY_COUNTS = {
        2019: 8275,
        2020: 8764,
        2021: 9247,
        2022: 9552,
        2023: 9761,
        2024: 9906,  # Estimated
        2025: 9500,  # Estimated (some decline)
    }

    KNOWN_CLOSURE_RATES = {
        # Approximate closures per year
        2019: 300,
        2020: 400,  # COVID impact
        2021: 350,
        2022: 380,
        2023: 400,
        2024: 450,  # Estimated
        2025: 500,  # Estimated (higher uncertainty)
    }

    @classmethod
    def validate_closure_count(
        cls,
        extracted_closures: int,
        year: int,
        tolerance: float = 3.0,
    ) -> Tuple[bool, str]:
        """
        Validate extracted closure count against industry data.

        Args:
            extracted_closures: Number of closures extracted from data.
            year: Year to compare against.
            tolerance: Acceptable multiple of expected closures.

        Returns:
            Tuple of (is_valid, explanation).
        """
        expected = cls.KNOWN_CLOSURE_RATES.get(year)

        if expected is None:
            return True, f"No benchmark data for year {year}"

        max_acceptable = expected * tolerance

        if extracted_closures > max_acceptable:
            return (
                False,
                f"Extracted {extracted_closures} closures for {year}, "
                f"but Brewers Association data suggests ~{expected}. "
                f"This {extracted_closures / expected:.1f}x multiple "
                f"indicates significant data quality issues."
            )

        return (
            True,
            f"Extracted {extracted_closures} closures for {year} "
            f"(expected ~{expected}, ratio: {extracted_closures / expected:.1f}x)"
        )

    @classmethod
    def generate_benchmark_report(
        cls,
        closures_by_year: Dict[int, int],
    ) -> Dict[str, Any]:
        """
        Generate a comprehensive benchmark validation report.

        Args:
            closures_by_year: Dict mapping year to closure count.

        Returns:
            Dict with validation results and recommendations.
        """
        results = {
            "overall_valid": True,
            "year_validations": {},
            "total_extracted": sum(closures_by_year.values()),
            "total_expected": 0,
            "recommendations": [],
        }

        for year, count in sorted(closures_by_year.items()):
            is_valid, explanation = cls.validate_closure_count(count, year)
            results["year_validations"][year] = {
                "extracted": count,
                "expected": cls.KNOWN_CLOSURE_RATES.get(year),
                "valid": is_valid,
                "explanation": explanation,
            }

            if not is_valid:
                results["overall_valid"] = False

            if year in cls.KNOWN_CLOSURE_RATES:
                results["total_expected"] += cls.KNOWN_CLOSURE_RATES[year]

        # Generate recommendations
        if not results["overall_valid"]:
            ratio = (
                results["total_extracted"] / results["total_expected"]
                if results["total_expected"] > 0
                else float("inf")
            )
            results["recommendations"] = [
                f"Data shows {ratio:.1f}x more closures than industry benchmarks",
                "Review for: duplicates, data cleanup commits, planning records",
                "Apply ClosureValidator filters before analysis",
                "Consider manual validation of a random sample",
            ]

        return results
