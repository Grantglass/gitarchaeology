"""
Core module for extracting historical data from Git repositories.

This module provides the GitHistoryExtractor class, which traverses commit
histories to identify when records were added, modified, or removed from
version-controlled databases.
"""

import csv
import io
import json
import logging
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Set, Tuple

from git import Repo

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ChangeType(Enum):
    """Classification of record changes between commits."""

    ENTRY = "entry"  # New record added
    EXIT = "exit"  # Record removed
    STATUS_CHANGE = "status_change"  # Record modified (e.g., marked as closed)
    MODIFICATION = "modification"  # Other field changes


@dataclass
class ChangeEvent:
    """Container for a detected change event."""

    record_id: str
    change_type: ChangeType
    timestamp: datetime
    commit_sha: str
    before_state: Optional[Dict[str, Any]] = None
    after_state: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None


class GitHistoryExtractor:
    """
    Extract historical record changes from a Git-versioned database.

    This class provides methods to traverse commit history, parse database
    snapshots at each commit, and identify entry/exit events.

    Example:
        >>> extractor = GitHistoryExtractor("/path/to/repo")
        >>> extractor.set_target_file("data/records.csv")
        >>> extractor.set_id_column("id")
        >>> events = extractor.extract_changes()
    """

    def __init__(self, repo_path: str):
        """
        Initialize the extractor with a repository path.

        Args:
            repo_path: Path to a cloned Git repository.
        """
        self.repo_path = Path(repo_path)
        self.repo: Optional[Repo] = None
        self._target_file: Optional[str] = None
        self._id_column: str = "id"
        self._parser: Callable = self._default_csv_parser
        self._status_column: Optional[str] = None
        self._closed_values: Set[str] = {"closed", "inactive", "defunct"}

        if self.repo_path.exists():
            try:
                self.repo = Repo(str(self.repo_path))
            except Exception as e:
                logger.warning(f"Could not initialize repo at {repo_path}: {e}")

    def clone_repository(
        self,
        repo_url: str,
        branch: str = "main",
    ) -> None:
        """
        Clone a repository from a remote URL.

        Args:
            repo_url: Git URL to clone from.
            branch: Branch to clone (default: main).
        """
        if self.repo_path.exists():
            logger.info(f"Repository already exists at {self.repo_path}")
            self.repo = Repo(str(self.repo_path))
            return

        logger.info(f"Cloning {repo_url} to {self.repo_path}")
        self.repo = Repo.clone_from(repo_url, str(self.repo_path), branch=branch)

    def set_target_file(self, file_path: str) -> "GitHistoryExtractor":
        """
        Set the database file to track through history.

        Args:
            file_path: Path relative to repository root (e.g., "data/records.csv").

        Returns:
            Self for method chaining.
        """
        self._target_file = file_path
        return self

    def set_id_column(self, column_name: str) -> "GitHistoryExtractor":
        """
        Set the column used to identify unique records.

        Args:
            column_name: Name of the ID column.

        Returns:
            Self for method chaining.
        """
        self._id_column = column_name
        return self

    def set_status_tracking(
        self,
        column_name: str,
        closed_values: Optional[Set[str]] = None,
    ) -> "GitHistoryExtractor":
        """
        Configure status-based closure detection.

        Some databases mark records as closed rather than deleting them.
        This method configures detection of such status changes.

        Args:
            column_name: Column containing status information.
            closed_values: Set of values indicating closure (default: {"closed", "inactive", "defunct"}).

        Returns:
            Self for method chaining.
        """
        self._status_column = column_name
        if closed_values:
            self._closed_values = closed_values
        return self

    def set_parser(
        self,
        parser: Callable[[str], Dict[str, Dict[str, Any]]],
    ) -> "GitHistoryExtractor":
        """
        Set a custom parser for the database file.

        Args:
            parser: Function that takes file content and returns a dict
                   mapping record IDs to record dictionaries.

        Returns:
            Self for method chaining.
        """
        self._parser = parser
        return self

    def _default_csv_parser(self, content: str) -> Dict[str, Dict[str, Any]]:
        """Parse CSV content into a dictionary keyed by ID column."""
        records = {}
        reader = csv.DictReader(io.StringIO(content))
        for row in reader:
            record_id = row.get(self._id_column)
            if record_id:
                records[record_id] = dict(row)
        return records

    def _json_parser(self, content: str) -> Dict[str, Dict[str, Any]]:
        """Parse JSON array content into a dictionary keyed by ID column."""
        data = json.loads(content)
        if isinstance(data, list):
            return {
                record.get(self._id_column): record
                for record in data
                if record.get(self._id_column)
            }
        return data

    def get_file_at_commit(self, commit, file_path: str) -> Optional[str]:
        """
        Retrieve file content at a specific commit.

        Args:
            commit: GitPython commit object.
            file_path: Path to file relative to repo root.

        Returns:
            File content as string, or None if file doesn't exist.
        """
        try:
            blob = commit.tree / file_path
            return blob.data_stream.read().decode("utf-8")
        except (KeyError, AttributeError):
            return None

    def iter_commits_for_file(
        self,
        max_commits: Optional[int] = None,
    ) -> Iterator[Tuple[Any, datetime]]:
        """
        Iterate through commits that modified the target file.

        Args:
            max_commits: Maximum number of commits to process.

        Yields:
            Tuples of (commit, commit_datetime).
        """
        if not self.repo:
            raise RuntimeError("Repository not initialized. Call clone_repository() first.")
        if not self._target_file:
            raise RuntimeError("Target file not set. Call set_target_file() first.")

        count = 0
        for commit in self.repo.iter_commits(paths=self._target_file):
            yield commit, commit.committed_datetime
            count += 1
            if max_commits and count >= max_commits:
                break

    def extract_changes(
        self,
        max_commits: Optional[int] = None,
    ) -> List[ChangeEvent]:
        """
        Extract all entry and exit events from commit history.

        This is the main method for reconstructing historical business dynamics.
        It compares consecutive snapshots to identify:
        - New records (entries)
        - Deleted records (exits)
        - Status changes (e.g., marked as "closed")

        Args:
            max_commits: Maximum commits to process (None for all).

        Returns:
            List of ChangeEvent objects sorted by timestamp.
        """
        if not self._target_file:
            raise RuntimeError("Target file not set. Call set_target_file() first.")

        events: List[ChangeEvent] = []
        commits = list(self.iter_commits_for_file(max_commits))
        commits.sort(key=lambda x: x[1])  # Sort chronologically

        previous_records: Dict[str, Dict[str, Any]] = {}

        for commit, commit_time in commits:
            content = self.get_file_at_commit(commit, self._target_file)
            if not content:
                continue

            current_records = self._parser(content)

            if previous_records:
                # Detect exits (records that disappeared)
                for record_id, prev_data in previous_records.items():
                    if record_id not in current_records:
                        events.append(
                            ChangeEvent(
                                record_id=record_id,
                                change_type=ChangeType.EXIT,
                                timestamp=commit_time,
                                commit_sha=commit.hexsha,
                                before_state=prev_data,
                                after_state=None,
                            )
                        )

                # Detect status changes
                if self._status_column:
                    for record_id, curr_data in current_records.items():
                        if record_id in previous_records:
                            prev_status = previous_records[record_id].get(
                                self._status_column, ""
                            ).lower()
                            curr_status = curr_data.get(
                                self._status_column, ""
                            ).lower()

                            if (
                                prev_status not in self._closed_values
                                and curr_status in self._closed_values
                            ):
                                events.append(
                                    ChangeEvent(
                                        record_id=record_id,
                                        change_type=ChangeType.STATUS_CHANGE,
                                        timestamp=commit_time,
                                        commit_sha=commit.hexsha,
                                        before_state=previous_records[record_id],
                                        after_state=curr_data,
                                        metadata={"status_change": f"{prev_status} -> {curr_status}"},
                                    )
                                )

                # Detect entries (new records)
                for record_id, curr_data in current_records.items():
                    if record_id not in previous_records:
                        events.append(
                            ChangeEvent(
                                record_id=record_id,
                                change_type=ChangeType.ENTRY,
                                timestamp=commit_time,
                                commit_sha=commit.hexsha,
                                before_state=None,
                                after_state=curr_data,
                            )
                        )

            previous_records = current_records

        logger.info(f"Extracted {len(events)} change events from {len(commits)} commits")
        return sorted(events, key=lambda e: e.timestamp)

    def extract_exits_only(
        self,
        max_commits: Optional[int] = None,
    ) -> List[ChangeEvent]:
        """
        Extract only exit events (closures/deletions).

        Convenience method for closure analysis.

        IMPORTANT: Raw exits include data artifacts (cleanup, duplicates, etc.).
        Use validators.ClosureValidator to filter before analysis.

        Args:
            max_commits: Maximum commits to process.

        Returns:
            List of exit ChangeEvent objects.
        """
        all_events = self.extract_changes(max_commits)
        return [
            e for e in all_events
            if e.change_type in (ChangeType.EXIT, ChangeType.STATUS_CHANGE)
        ]

    def get_commit_messages(
        self,
        max_commits: Optional[int] = None,
    ) -> Dict[str, str]:
        """
        Retrieve commit messages for validation purposes.

        Args:
            max_commits: Maximum commits to process.

        Returns:
            Dict mapping commit SHA to commit message.
        """
        if not self.repo:
            raise RuntimeError("Repository not initialized.")

        messages = {}
        for commit, _ in self.iter_commits_for_file(max_commits):
            messages[commit.hexsha] = commit.message
        return messages

    def get_snapshot_at_date(
        self,
        target_date: datetime,
    ) -> Dict[str, Dict[str, Any]]:
        """
        Get database state at a specific point in time.

        Args:
            target_date: The date to retrieve the snapshot for.

        Returns:
            Dictionary of records as they existed at that date.
        """
        if not self._target_file:
            raise RuntimeError("Target file not set.")

        for commit, commit_time in self.iter_commits_for_file():
            if commit_time <= target_date:
                content = self.get_file_at_commit(commit, self._target_file)
                if content:
                    return self._parser(content)

        return {}
