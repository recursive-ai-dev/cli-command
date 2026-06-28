"""Abstract base class for all CLI integrations.

Every supported AI coding assistant (aider, claude, codex, gemini, etc.) must
subclass :class:`CLIBase` and implement the four abstract methods:

* :meth:`is_installed` – check whether the CLI binary is on ``$PATH``.
* :meth:`build_command` – construct the full argument list for a request.
* :meth:`parse_output` – turn raw stdout/stderr into a cleaned response.

The base class also provides shared helpers such as environment merging and
ANSI-stripping.
"""

from __future__ import annotations

import os
import re
import logging
from abc import ABC, abstractmethod
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences (colour / cursor control codes) from *text*.

    Parameters
    ----------
    text:
        Raw string that may contain ``\\x1b[…`` sequences.

    Returns
    -------
    str
        *text* with all ANSI CSI sequences stripped out.
    """
    return re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', text)


# ---------------------------------------------------------------------------
# CLIBase
# ---------------------------------------------------------------------------

class CLIBase(ABC):
    """Abstract base for every CLI wrapper.

    Subclasses must set the four class-level metadata attributes and implement
    all ``@abstractmethod`` methods.

    Parameters
    ----------
    profile_config:
        A dictionary drawn from the user's settings that may contain
        ``command``, ``args``, and ``env`` entries.  These allow per-profile
        overrides of the default CLI binary, extra arguments, and environment
        variables.
    """

    # Subclasses MUST override these class attributes.
    name: str
    """Machine-readable identifier used throughout the application (e.g. ``"aider"``)."""

    display_name: str
    """Human-facing label shown in the UI (e.g. ``"Aider"``)."""

    command: str
    """Default CLI binary name looked up via ``shutil.which`` (e.g. ``"aider"``)."""

    description: str
    """One-line description of what this CLI does."""

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self, profile_config: dict[str, Any]) -> None:
        """Store the profile configuration for later use.

        Parameters
        ----------
        profile_config:
            Dictionary with optional keys ``"command"``, ``"args"``, and
            ``"env"``.
        """
        self._profile_config: dict[str, Any] = profile_config or {}
        self._command_override: str | None = self._profile_config.get("command")
        self._extra_args: list[str] = list(self._profile_config.get("args", []))
        self._extra_env: dict[str, str] = {
            str(k): str(v)
            for k, v in self._profile_config.get("env", {}).items()
        }

    # ------------------------------------------------------------------
    # Abstract interface
    # ------------------------------------------------------------------

    @abstractmethod
    def is_installed(self) -> bool:
        """Return ``True`` if the CLI binary is available on ``$PATH``.

        Implementations should use :func:`shutil.which` to perform the check.
        """

    @abstractmethod
    def build_command(
        self,
        message: str,
        cwd: str,
        extra_args: list[str] | None = None,
    ) -> list[str]:
        """Build the full command list for :func:`subprocess.Popen`.

        Parameters
        ----------
        message:
            The user prompt to send to the CLI.
        cwd:
            Working directory for the subprocess (not used by all CLIs).
        extra_args:
            Additional arguments injected at runtime (e.g. from the UI).

        Returns
        -------
        list[str]
            A ready-to-execute argument list starting with the binary name.
        """

    @abstractmethod
    def parse_output(self, stdout: str, stderr: str) -> tuple[str, str]:
        """Parse raw process output into a cleaned response.

        Parameters
        ----------
        stdout:
            Captured standard output from the CLI process.
        stderr:
            Captured standard error from the CLI process.

        Returns
        -------
        tuple[str, str]
            ``(clean_response, raw_output)`` where *clean_response* is the
            user-facing text and *raw_output* is the full, unprocessed output
            (useful for debugging / logs).
        """

    # ------------------------------------------------------------------
    # Shared helpers (overridable)
    # ------------------------------------------------------------------

    def get_env(self, cwd: str) -> dict[str, str]:
        """Return a merged environment for the subprocess.

        The merge order is:

        1. ``os.environ`` (current process environment)
        2. Profile-level ``env`` overrides
        3. ``PWD`` set to *cwd*

        Parameters
        ----------
        cwd:
            Working directory that will be exposed as ``$PWD``.

        Returns
        -------
        dict[str, str]
            The combined environment dictionary.
        """
        env = os.environ.copy()
        env.update(self._extra_env)
        env["PWD"] = cwd
        return env

    def supports_streaming(self) -> bool:
        """Whether this CLI can stream output line-by-line.

        Returns ``False`` by default.  Override in subclasses that support
        streaming output.
        """
        return False

    def get_initial_prompt_args(self) -> list[str]:
        """Return arguments needed to initialise a persistent session.

        Some CLIs accept session-initialisation flags (e.g. ``--model``).
        Returns an empty list by default.
        """
        return []