"""Codex CLI integration.

Wraps OpenAI's `Codex CLI <https://github.com/openai/codex>`_ tool which
provides an AI-powered coding assistant in the terminal.
"""

from __future__ import annotations

import logging
import shutil
from typing import Any

from .cli_base import CLIBase, strip_ansi

logger = logging.getLogger(__name__)


class CodexCLI(CLIBase):
    """Integration for *Codex CLI*.

    Parameters
    ----------
    profile_config:
        Per-profile configuration dictionary (``command``, ``args``, ``env``).
    """

    name: str = "codex-cli"
    display_name: str = "Codex CLI"
    command: str = "codex"
    description: str = "Codex CLI – OpenAI's terminal coding agent"

    # ------------------------------------------------------------------
    # Abstract implementations
    # ------------------------------------------------------------------

    def is_installed(self) -> bool:
        """Check whether ``codex`` is available on ``$PATH``.

        Returns
        -------
        bool
        """
        binary = self._command_override or self.command
        result = shutil.which(binary) is not None
        if not result:
            logger.debug("codex binary '%s' not found on PATH", binary)
        return result

    def build_command(
        self,
        message: str,
        cwd: str,
        extra_args: list[str] | None = None,
    ) -> list[str]:
        """Construct the full ``codex`` invocation.

        Uses ``--quiet`` to suppress status noise and passes the user
        message as a positional argument.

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
            "--quiet",
            message,
        ]

        # Merge profile-level extra args
        cmd.extend(self._extra_args)

        # Merge runtime extra args
        if extra_args:
            cmd.extend(extra_args)

        logger.debug("codex command built: %s", cmd)
        return cmd

    def parse_output(self, stdout: str, stderr: str) -> tuple[str, str]:
        """Parse Codex CLI output.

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
        """Codex CLI does not support streaming in this integration.

        Returns
        -------
        bool
            Always ``False``.
        """
        return False