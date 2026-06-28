"""Claude Code CLI integration.

Wraps Anthropic's `Claude Code <https://docs.anthropic.com/en/docs/claude-code>`_
command-line assistant.  Claude Code supports a ``-p`` (print) mode that
accepts a single prompt, produces output, and exits — ideal for GUI
integration.
"""

from __future__ import annotations

import logging
import shutil
from typing import Any

from .cli_base import CLIBase, strip_ansi

logger = logging.getLogger(__name__)


class ClaudeCodeCLI(CLIBase):
    """Integration for *Claude Code*.

    Parameters
    ----------
    profile_config:
        Per-profile configuration dictionary (``command``, ``args``, ``env``).
    """

    name: str = "claude-code"
    display_name: str = "Claude Code"
    command: str = "claude"
    description: str = "Claude Code – Anthropic's AI coding agent"

    # ------------------------------------------------------------------
    # Abstract implementations
    # ------------------------------------------------------------------

    def is_installed(self) -> bool:
        """Check whether ``claude`` is available on ``$PATH``.

        Returns
        -------
        bool
        """
        binary = self._command_override or self.command
        result = shutil.which(binary) is not None
        if not result:
            logger.debug("claude binary '%s' not found on PATH", binary)
        return result

    def build_command(
        self,
        message: str,
        cwd: str,
        extra_args: list[str] | None = None,
    ) -> list[str]:
        """Construct the full ``claude`` invocation.

        Uses ``-p`` for non-interactive print mode and ``--output-format text``
        to request plain text / markdown output.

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
            "--output-format", "text",
        ]

        # Merge profile-level extra args
        cmd.extend(self._extra_args)

        # Merge runtime extra args
        if extra_args:
            cmd.extend(extra_args)

        logger.debug("claude command built: %s", cmd)
        return cmd

    def parse_output(self, stdout: str, stderr: str) -> tuple[str, str]:
        """Parse Claude Code output.

        Claude Code outputs plain text / markdown.  ANSI escape codes are
        stripped and leading/trailing whitespace is trimmed.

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
        """Claude Code is used in print mode; streaming is not supported.

        Returns
        -------
        bool
            Always ``False``.
        """
        return False