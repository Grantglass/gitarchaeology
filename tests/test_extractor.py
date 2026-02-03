"""Tests for GitHistoryExtractor."""

import csv
import io
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from gitarchaeology.extractor import ChangeEvent, ChangeType, GitHistoryExtractor


class TestGitHistoryExtractor:
    """Test suite for GitHistoryExtractor."""

    def test_init_nonexistent_path(self):
        """Test initialization with non-existent path."""
        extractor = GitHistoryExtractor("/nonexistent/path")
        assert extractor.repo is None

    def test_set_target_file(self):
        """Test target file configuration."""
        extractor = GitHistoryExtractor("/tmp/test")
        result = extractor.set_target_file("data/records.csv")
        assert result is extractor  # Method chaining
        assert extractor._target_file == "data/records.csv"

    def test_set_id_column(self):
        """Test ID column configuration."""
        extractor = GitHistoryExtractor("/tmp/test")
        result = extractor.set_id_column("record_id")
        assert result is extractor
        assert extractor._id_column == "record_id"

    def test_set_status_tracking(self):
        """Test status tracking configuration."""
        extractor = GitHistoryExtractor("/tmp/test")
        result = extractor.set_status_tracking("status", {"closed", "defunct"})
        assert result is extractor
        assert extractor._status_column == "status"
        assert "closed" in extractor._closed_values
        assert "defunct" in extractor._closed_values

    def test_default_csv_parser(self):
        """Test default CSV parser."""
        extractor = GitHistoryExtractor("/tmp/test")
        extractor.set_id_column("id")

        csv_content = "id,name,city\n1,Brewery A,Durham\n2,Brewery B,Raleigh\n"
        records = extractor._default_csv_parser(csv_content)

        assert len(records) == 2
        assert "1" in records
        assert records["1"]["name"] == "Brewery A"
        assert records["2"]["city"] == "Raleigh"

    def test_json_parser(self):
        """Test JSON parser."""
        extractor = GitHistoryExtractor("/tmp/test")
        extractor.set_id_column("id")

        json_content = '[{"id": "1", "name": "Test"}, {"id": "2", "name": "Test2"}]'
        records = extractor._json_parser(json_content)

        assert len(records) == 2
        assert "1" in records
        assert records["1"]["name"] == "Test"

    def test_extract_changes_without_target_file_raises(self):
        """Test that extract_changes raises without target file."""
        extractor = GitHistoryExtractor("/tmp/test")
        with pytest.raises(RuntimeError, match="Target file not set"):
            extractor.extract_changes()


class TestChangeEvent:
    """Test suite for ChangeEvent dataclass."""

    def test_change_event_creation(self):
        """Test ChangeEvent creation."""
        event = ChangeEvent(
            record_id="123",
            change_type=ChangeType.EXIT,
            timestamp=datetime(2024, 1, 15),
            commit_sha="abc123",
            before_state={"name": "Test Brewery"},
            after_state=None,
        )

        assert event.record_id == "123"
        assert event.change_type == ChangeType.EXIT
        assert event.timestamp.year == 2024
        assert event.before_state["name"] == "Test Brewery"


class TestChangeType:
    """Test suite for ChangeType enum."""

    def test_change_types(self):
        """Test ChangeType values."""
        assert ChangeType.ENTRY.value == "entry"
        assert ChangeType.EXIT.value == "exit"
        assert ChangeType.STATUS_CHANGE.value == "status_change"
        assert ChangeType.MODIFICATION.value == "modification"
