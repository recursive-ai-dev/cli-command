"""
Git operations manager built on top of *gitpython*.

Provides a high-level wrapper around common Git actions (status, diff,
commit, branch management, log) used throughout the application.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from git import GitCommandError, InvalidGitRepositoryError, Repo

logger = logging.getLogger(__name__)


class GitManager:
    """Thin convenience layer over *gitpython* for the application.

    Every public method accepts a filesystem *path* that should point at
    (or inside) a Git working tree.  Methods that cannot open the repo
    return ``None`` / ``False`` / empty collections rather than raising.
    """

    def __init__(self) -> None:
        """Initialise the manager (no-op — stateless helper)."""
        pass

    # ------------------------------------------------------------------ core

    def get_repo(self, path: str) -> Repo | None:
        """Open the Git repository at *path*.

        Parameters
        ----------
        path:
            Absolute path to a directory inside a Git working tree (or the
            working tree root itself).

        Returns
        -------
        git.Repo | None
            The opened :class:`~git.Repo` instance, or ``None`` if *path*
            is not inside a valid repository.
        """
        try:
            return Repo(path)
        except (InvalidGitRepositoryError, GitCommandError, OSError) as exc:
            logger.debug("Failed to open repo at %s: %s", path, exc)
            return None

    def is_git_repo(self, path: str) -> bool:
        """Return ``True`` when *path* is inside a Git working tree."""
        return self.get_repo(path) is not None

    # -------------------------------------------------------------- branches

    def get_branch(self, path: str) -> str | None:
        """Return the name of the currently checked-out branch.

        Returns ``None`` if the path is not a repository or the repo is in
        a detached-HEAD state.
        """
        repo = self.get_repo(path)
        if repo is None:
            return None
        try:
            if repo.head.is_detached:
                return None
            return str(repo.active_branch)
        except (TypeError, ValueError) as exc:
            logger.debug("Could not determine branch at %s: %s", path, exc)
            return None

    def get_branches(self, path: str) -> list[str]:
        """Return a list of all local branch names.

        The currently active branch (if any) is included in the list.
        """
        repo = self.get_repo(path)
        if repo is None:
            return []
        try:
            return [str(h.name) for h in repo.heads]
        except (GitCommandError, OSError) as exc:
            logger.debug("Could not list branches at %s: %s", path, exc)
            return []

    def checkout_branch(self, path: str, branch: str) -> bool:
        """Check out a local branch by *name*.

        Returns ``True`` on success, ``False`` otherwise.
        """
        repo = self.get_repo(path)
        if repo is None:
            return False
        try:
            repo.git.checkout(branch)
            return True
        except (GitCommandError, OSError) as exc:
            logger.warning("Failed to checkout '%s' at %s: %s", branch, path, exc)
            return False

    def create_branch(self, path: str, name: str) -> bool:
        """Create (and check out) a new local branch.

        Returns ``True`` on success, ``False`` otherwise.
        """
        repo = self.get_repo(path)
        if repo is None:
            return False
        try:
            # git checkout -b <name>
            repo.git.checkout("-b", name)
            return True
        except (GitCommandError, OSError) as exc:
            logger.warning("Failed to create branch '%s' at %s: %s", name, path, exc)
            return False

    # --------------------------------------------------------------- status

    def get_status(self, path: str) -> dict[str, Any]:
        """Return a summary of the working-tree status.

        Returns
        -------
        dict
            ``{"branch": str, "changed_files": list[dict]}`` where each
            ``changed_file`` is ``{"path": str, "status": str}``.

            Status codes follow the short porcelain format:

            * ``M``  — modified
            * ``A``  — added
            * ``D``  — deleted
            * ``R``  — renamed
            * ``C``  — copied
            * ``??`` — untracked
            * ``!``  — ignored
        """
        repo = self.get_repo(path)
        if repo is None:
            return {"branch": "", "changed_files": []}

        branch = self.get_branch(path) or ""
        changed_files: list[dict[str, str]] = []

        try:
            # Staged changes
            for diff in repo.index.diff("HEAD"):
                status = "M"
                if diff.new_file:
                    status = "A"
                elif diff.deleted_file:
                    status = "D"
                elif diff.renamed:
                    status = "R"
                changed_files.append({"path": diff.a_path or diff.b_path, "status": status})

            # Unstaged changes (modified & deleted)
            for diff in repo.index.diff(None):
                if diff.deleted_file:
                    changed_files.append({"path": diff.a_path or diff.b_path, "status": "D"})
                else:
                    changed_files.append({"path": diff.a_path or diff.b_path, "status": "M"})

            # Untracked files
            untracked = repo.untracked_files
            for fp in untracked:
                changed_files.append({"path": fp, "status": "??"})
        except (GitCommandError, OSError) as exc:
            logger.debug("Could not get status at %s: %s", path, exc)

        return {"branch": branch, "changed_files": changed_files}

    # ----------------------------------------------------------------- diff

    def get_diff(self, path: str, staged: bool = False) -> list[dict[str, Any]]:
        """Return a parsed, structured list of file diffs.

        Parameters
        ----------
        path:
            Repository path.
        staged:
            When ``True``, diff the index (staged) against HEAD.  Otherwise
            diff the working tree against the index.

        Returns
        -------
        list[dict]
            Each element is ``{"file": str, "lines": list[dict]}`` where a
            *line* dict has ``type`` (``"add"`` / ``"remove"`` /
            ``"context"`` / ``"header"``), ``content`` (the raw text), and
            optional ``old_line`` / ``new_line`` integers.
        """
        repo = self.get_repo(path)
        if repo is None:
            return []

        try:
            raw = repo.git.diff("--cached" if staged else None)
        except (GitCommandError, OSError) as exc:
            logger.debug("Could not get diff at %s: %s", path, exc)
            return []

        return self._parse_unified_diff(raw)

    def get_file_diff(self, path: str, file_path: str, staged: bool = False) -> str:
        """Return the raw unified-diff text for a single *file_path*.

        Parameters
        ----------
        path:
            Repository path.
        file_path:
            Relative path to the file inside the repository.
        staged:
            When ``True``, show staged changes; otherwise show unstaged.
        """
        repo = self.get_repo(path)
        if repo is None:
            return ""

        try:
            args = ["--cached"] if staged else []
            args.extend(["--", file_path])
            return repo.git.diff(*args)
        except (GitCommandError, OSError) as exc:
            logger.debug("Could not get file diff for %s at %s: %s", file_path, path, exc)
            return ""

    # --------------------------------------------------------------- commit

    def commit(
        self,
        path: str,
        message: str,
        files: list[str] | None = None,
    ) -> str | None:
        """Stage *files* (or everything) and commit.

        Parameters
        ----------
        path:
            Repository path.
        message:
            Commit message.
        files:
            Optional list of file paths to stage.  When ``None``, all
            changes are staged (``git add -A``).

        Returns
        -------
        str | None
            The full commit SHA on success, or ``None`` on failure.
        """
        repo = self.get_repo(path)
        if repo is None:
            return None

        try:
            if files is not None:
                for fp in files:
                    repo.git.add("--", fp)
            else:
                repo.git.add("-A")

            commit = repo.index.commit(message)
            return commit.hexsha
        except (GitCommandError, OSError) as exc:
            logger.warning("Commit failed at %s: %s", path, exc)
            return None

    # ------------------------------------------------------------------ log

    def get_log(self, path: str, count: int = 20) -> list[dict[str, str]]:
        """Return recent commit history.

        Parameters
        ----------
        path:
            Repository path.
        count:
            Maximum number of commits to return.

        Returns
        -------
        list[dict]
            Each element is ``{"hash", "short_hash", "message", "author", "date"}``.
        """
        repo = self.get_repo(path)
        if repo is None:
            return []

        entries: list[dict[str, str]] = []
        try:
            for commit in repo.iter_commits(max_count=count):
                entries.append(
                    {
                        "hash": commit.hexsha,
                        "short_hash": commit.hexsha[:7],
                        "message": commit.message.strip().split("\n", 1)[0],
                        "author": str(commit.author),
                        "date": commit.committed_datetime.isoformat(),
                    }
                )
        except (GitCommandError, OSError) as exc:
            logger.debug("Could not get log at %s: %s", path, exc)

        return entries

    # -------------------------------------------------------- private helpers

    @staticmethod
    def _parse_unified_diff(raw: str) -> list[dict[str, Any]]:
        """Parse a raw unified-diff string into structured data.

        This is a best-effort parser that handles standard unified diffs
        produced by ``git diff``.
        """
        if not raw.strip():
            return []

        # Regex for the @@ hunk header
        hunk_re = re.compile(
            r"^@@\s+-(\d+)(?:,(\d+))?\s+\+(\d+)(?:,(\d+))?\s+@@"
        )
        # Regex for the --- / +++ file name headers
        old_file_re = re.compile(r"^---\s+(?:a/)?(.+)")
        new_file_re = re.compile(r"^\+\+\+\s+(?:b/)?(.+)")

        files: list[dict[str, Any]] = []
        current_file: str | None = None
        current_lines: list[dict[str, Any]] = []
        old_line: int | None = None
        new_line: int | None = None

        def _flush() -> None:
            nonlocal current_file, current_lines
            if current_file is not None and current_lines:
                files.append({"file": current_file, "lines": current_lines})
            current_lines = []

        for line in raw.splitlines():
            # Detect new file header pair
            if line.startswith("diff --git"):
                # Flush the previous file
                _flush()
                current_file = None
                # Try to extract the file name from the diff --git line
                # format: diff --git a/path b/path
                parts = line.split(" b/")
                if len(parts) == 2:
                    current_file = parts[1]
                continue

            if old_file_re.match(line):
                # Capture old-file name (override if we didn't get it above)
                m = old_file_re.match(line)
                if m and current_file is None:
                    current_file = m.group(1)
                # Always add as header line
                current_lines.append(
                    {"type": "header", "content": line, "old_line": None, "new_line": None}
                )
                continue

            if new_file_re.match(line):
                m = new_file_re.match(line)
                if m and current_file is None:
                    current_file = m.group(1)
                current_lines.append(
                    {"type": "header", "content": line, "old_line": None, "new_line": None}
                )
                continue

            # Hunk header
            hunk_match = hunk_re.match(line)
            if hunk_match:
                old_line = int(hunk_match.group(1))
                new_line = int(hunk_match.group(3))
                current_lines.append(
                    {"type": "header", "content": line, "old_line": None, "new_line": None}
                )
                continue

            # Diff content lines
            if line.startswith("+"):
                current_lines.append(
                    {
                        "type": "add",
                        "content": line,
                        "old_line": None,
                        "new_line": new_line,
                    }
                )
                if new_line is not None:
                    new_line += 1
            elif line.startswith("-"):
                current_lines.append(
                    {
                        "type": "remove",
                        "content": line,
                        "old_line": old_line,
                        "new_line": None,
                    }
                )
                if old_line is not None:
                    old_line += 1
            elif line.startswith(" "):
                current_lines.append(
                    {
                        "type": "context",
                        "content": line,
                        "old_line": old_line,
                        "new_line": new_line,
                    }
                )
                if old_line is not None:
                    old_line += 1
                if new_line is not None:
                    new_line += 1
            else:
                # Other lines (e.g. binary diff markers, no-newline markers)
                current_lines.append(
                    {
                        "type": "header",
                        "content": line,
                        "old_line": None,
                        "new_line": None,
                    }
                )

        # Flush the last file
        _flush()

        return files