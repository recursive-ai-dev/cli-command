"""Gemini CLI integration.

Wraps Google's `Gemini CLI <https://github.com/google-gemini/gemini-cli>`_
which provides AI-powered assistance directly from the terminal.
"""

from __future__ import annotations

import logging
import shutil
from typing import Any

from .cli_base import CLIBase, strip_ansi

logger = logging.getLogger(__name__)


class GeminiCLI(CLIBase):
    """Integration for *Gemini CLI*.

    Parameters
    ----------
    profile_config:
        Per-profile configuration dictionary (``command``, ``args``, ``env``).
    """

    name: str = "gemini-cli"
    display_name: str = "Gemini CLI"
    command: str = "gemini"
    description: str = "Gemini CLI – Google's AI coding agent"

    # ------------------------------------------------------------------
    # Abstract implementations
    # ------------------------------------------------------------------

    def is_installed(self) -> bool:
        """Check whether ``gemini`` is available on ``$PATH``.

        Returns
        -------
        bool
        """
        binary = self._command_override or self.command
        result = shutil.which(binary) is not None
        if not result:
            logger.debug("gemini binary '%s' not found on PATH", binary)
        return result

    def build_command(
        self,
        message: str,
        cwd: str,
        extra_args: list[str] | None = None,
    ) -> list[str]:
        """Construct the full ``gemini`` invocation.

        Uses ``-p`` to pass the prompt non-interactively.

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
            "-p", message,
        ]

        # Merge profile-level extra args
        cmd.extend(self._extra_args)

        # Merge runtime extra args
        if extra_args:
            cmd.extend(extra_args)

        logger.debug("gemini command built: %s", cmd)
        return cmd

    def parse_output(self, stdout: str, stderr: str) -> tuple[str, str]:
        """Parse Gemini CLI output.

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
        """Gemini CLI does not support streaming in this integration.

        Returns
        -------
        bool
            Always ``False``.
        """
        return False