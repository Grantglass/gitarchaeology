"""Tests for the validators module."""

from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

from gitarchaeology.extractor import ChangeEvent, ChangeType
from gitarchaeology.validators import (
    ClosureValidator,
    IndustryBenchmark,
    ValidationReport,
    ValidationResult,
)


class TestClosureValidator:
    """Test suite for ClosureValidator."""

    def test_init(self):
        """Test validator initialization."""
        validator = ClosureValidator()
        assert validator.MIN_LIFESPAN_DAYS == 30
        assert validator.BULK_COMMIT_THRESHOLD == 50

    def test_set_all_events(self):
        """Test setting event history."""
        validator = ClosureValidator()
        events = [
            ChangeEvent(
                record_id="123",
                change_type=ChangeType.ENTRY,
                timestamp=datetime(2024, 1, 1),
                commit_sha="abc123",
            ),
            ChangeEvent(
                record_id="123",
                change_type=ChangeType.EXIT,
                timestamp=datetime(2024, 6, 1),
                commit_sha="def456",
            ),
        ]
        result = validator.set_all_events(events)
        assert result is validator  # Method chaining
        assert "123" in validator._entries_by_id
        assert "123" in validator._exits_by_id

    def test_reappearance_detection(self):
        """Test that records reappearing are excluded."""
        validator = ClosureValidator()

        # Entry -> Exit -> Entry again (reappearance)
        events = [
            ChangeEvent(
                record_id="123",
                change_type=ChangeType.ENTRY,
                timestamp=datetime(2024, 1, 1),
                commit_sha="abc123",
            ),
            ChangeEvent(
                record_id="123",
                change_type=ChangeType.EXIT,
                timestamp=datetime(2024, 3, 1),
                commit_sha="def456",
            ),
            ChangeEvent(
                record_id="123",
                change_type=ChangeType.ENTRY,
                timestamp=datetime(2024, 4, 1),  # Reappears within a year
                commit_sha="ghi789",
            ),
        ]
        validator.set_all_events(events)

        exit_event = events[1]
        result = validator.validate_event(exit_event)

        assert not result.is_valid_closure
        assert "reappearance_detected" in result.exclusion_reasons

    def test_planning_status_excluded(self):
        """Test that 'planning' records are excluded."""
        validator = ClosureValidator()

        exit_event = ChangeEvent(
            record_id="123",
            change_type=ChangeType.EXIT,
            timestamp=datetime(2024, 6, 1),
            commit_sha="def456",
            before_state={"brewery_type": "planning", "name": "Future Brewery"},
        )

        validator.set_all_events([exit_event])
        result = validator.validate_event(exit_event)

        assert not result.is_valid_closure
        assert any("never_opened" in r for r in result.exclusion_reasons)

    def test_valid_closure(self):
        """Test that legitimate closures pass validation."""
        validator = ClosureValidator()

        events = [
            ChangeEvent(
                record_id="123",
                change_type=ChangeType.ENTRY,
                timestamp=datetime(2023, 1, 1),
                commit_sha="abc123",
            ),
            ChangeEvent(
                record_id="123",
                change_type=ChangeType.EXIT,
                timestamp=datetime(2024, 6, 1),  # 18 months later
                commit_sha="def456",
                before_state={"brewery_type": "micro", "name": "Closed Brewery"},
            ),
        ]
        validator.set_all_events(events)

        exit_event = events[1]
        result = validator.validate_event(exit_event)

        assert result.is_valid_closure
        assert result.confidence > 0.3

    def test_status_change_higher_confidence(self):
        """Test that status changes have higher confidence than deletions."""
        validator = ClosureValidator()

        status_change = ChangeEvent(
            record_id="123",
            change_type=ChangeType.STATUS_CHANGE,
            timestamp=datetime(2024, 6, 1),
            commit_sha="abc123",
            before_state={"brewery_type": "micro"},
            after_state={"brewery_type": "closed"},
        )

        deletion = ChangeEvent(
            record_id="456",
            change_type=ChangeType.EXIT,
            timestamp=datetime(2024, 6, 1),
            commit_sha="def456",
            before_state={"brewery_type": "micro"},
        )

        validator.set_all_events([status_change, deletion])

        status_result = validator.validate_event(status_change)
        deletion_result = validator.validate_event(deletion)

        # Status changes should have higher confidence
        assert status_result.confidence >= deletion_result.confidence

    def test_filter_valid_closures(self):
        """Test filtering a list of closures."""
        validator = ClosureValidator()

        events = [
            # Valid closure
            ChangeEvent(
                record_id="valid",
                change_type=ChangeType.STATUS_CHANGE,
                timestamp=datetime(2024, 6, 1),
                commit_sha="abc123",
                before_state={"brewery_type": "micro"},
                after_state={"brewery_type": "closed"},
            ),
            # Invalid - planning status
            ChangeEvent(
                record_id="invalid",
                change_type=ChangeType.EXIT,
                timestamp=datetime(2024, 6, 1),
                commit_sha="def456",
                before_state={"brewery_type": "planning"},
            ),
        ]

        validator.set_all_events(events)
        valid_events, report = validator.filter_valid_closures(events)

        assert len(valid_events) == 1
        assert valid_events[0].record_id == "valid"
        assert report.total_events == 2
        assert report.valid_closures == 1
        assert report.excluded_events == 1


class TestIndustryBenchmark:
    """Test suite for IndustryBenchmark."""

    def test_validate_closure_count_within_tolerance(self):
        """Test validation when count is within tolerance."""
        is_valid, message = IndustryBenchmark.validate_closure_count(
            extracted_closures=400,
            year=2023,
            tolerance=3.0,
        )
        assert is_valid
        assert "400" in message

    def test_validate_closure_count_exceeds_tolerance(self):
        """Test validation when count far exceeds benchmark."""
        is_valid, message = IndustryBenchmark.validate_closure_count(
            extracted_closures=5000,  # Way too high
            year=2023,
            tolerance=3.0,
        )
        assert not is_valid
        assert "data quality issues" in message

    def test_generate_benchmark_report(self):
        """Test benchmark report generation."""
        closures_by_year = {
            2022: 400,
            2023: 450,
            2024: 500,
        }

        report = IndustryBenchmark.generate_benchmark_report(closures_by_year)

        assert "overall_valid" in report
        assert "year_validations" in report
        assert "total_extracted" in report
        assert report["total_extracted"] == 1350

    def test_benchmark_report_invalid_data(self):
        """Test benchmark report with implausible data."""
        closures_by_year = {
            2022: 5000,  # Way too high
            2023: 6000,
        }

        report = IndustryBenchmark.generate_benchmark_report(closures_by_year)

        assert not report["overall_valid"]
        assert len(report["recommendations"]) > 0
