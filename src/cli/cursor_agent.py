"""Cursor Agent CLI integration.

Wraps Cursor's agent CLI which provides AI-powered coding assistance
from the terminal.
"""

from __future__ import annotations

import logging
import shutil
from typing import Any

from .cli_base import CLIBase, strip_ansi

logger = logging.getLogger(__name__)


class CursorAgentCLI(CLIBase):
    """Integration for *Cursor Agent*.

    Parameters
    ----------
    profile_config:
        Per-profile configuration dictionary (``command``, ``args``, ``env``).
    """

    name: str = "cursor-agent"
    display_name: str = "Cursor Agent"
    command: str = "cursor-agent"
    description: str = "Cursor Agent – AI coding agent from Cursor"

    # ------------------------------------------------------------------
    # Abstract implementations
    # ------------------------------------------------------------------

    def is_installed(self) -> bool:
        """Check whether ``cursor-agent`` is available on ``$PATH``.

        Returns
        -------
        bool
        """
        binary = self._command_override or self.command
        result = shutil.which(binary) is not None
        if not result:
            logger.debug("cursor-agent binary '%s' not found on PATH", binary)
        return result

    def build_command(
        self,
        message: str,
        cwd: str,
        extra_args: list[str] | None = None,
    ) -> list[str]:
        """Construct the full ``cursor-agent`` invocation.

        The user message is passed as a positional argument.

        Parameters
        ----------
        message:
            The user prompt.
        cwd:
            Working directory (available for overrides).
        extra_args:
            Runtime arguments injected by the caller.

        Returns
        -------
        list[str]
            Ready-to-execute argument list.
        """
        binary = self._command_override or self.command
        cmd: list[str] = [
            binary,
            message,
        ]

        # Merge profile-level extra args
        cmd.extend(self._extra_args)

        # Merge runtime extra args
        if extra_args:
            cmd.extend(extra_args)

        logger.debug("cursor-agent command built: %s", cmd)
        return cmd

    def parse_output(self, stdout: str, stderr: str) -> tuple[str, str]:
        """Parse Cursor Agent CLI output.

        Strips ANSI codes and trims whitespace.

        Parameters
        ----------
        stdout:
            Raw standard output.
        stderr:
            Raw standard error.

        Returns
        -------
        tuple[str, str]
            ``(cleaned_response, full_raw_output)``
        """
        full_output = stdout + stderr
        cleaned = strip_ansi(stdout).strip()
        return cleaned, full_output

    # ------------------------------------------------------------------
    # Overrides
    # ------------------------------------------------------------------

    def supports_streaming(self) -> bool:
        """Cursor Agent CLI does not support streaming in this integration.

        Returns
        -------
        bool
            Always ``False``.
        """
        return False