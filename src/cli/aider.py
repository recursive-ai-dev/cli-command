"""Aider CLI integration.

Wraps the `aider <https://github.com/paul-gauthier/aider>`_ AI coding
assistant.  Aider operates in a request–response fashion: it accepts a
``--message`` flag, produces a response, and exits.
"""

from __future__ import annotations

import logging
import re
import shutil
from typing import Any

from .cli_base import CLIBase, strip_ansi

logger = logging.getLogger(__name__)


class AiderCLI(CLIBase):
    """Integration for the *Aider* AI coding assistant.

    Parameters
    ----------
    profile_config:
        Per-profile configuration dictionary (``command``, ``args``, ``env``).
    """

    name: str = "aider"
    display_name: str = "Aider"
    command: str = "aider"
    description: str = "Aider – AI pair programming in your terminal"

    def __init__(self, profile_config: dict[str, Any]) -> None:
        super().__init__(profile_config)
        # Resolve the model name from profile config for use in
        # get_initial_prompt_args.
        self._model: str | None = self._profile_config.get("model")

    # ------------------------------------------------------------------
    # Abstract implementations
    # ------------------------------------------------------------------

    def is_installed(self) -> bool:
        """Check whether ``aider`` is available on ``$PATH``.

        If a custom command was specified in the profile config that path
        is checked instead.

        Returns
        -------
        bool
        """
        binary = self._command_override or self.command
        result = shutil.which(binary) is not None
        if not result:
            logger.debug("aider binary '%s' not found on PATH", binary)
        return result

    def build_command(
        self,
        message: str,
        cwd: str,
        extra_args: list[str] | None = None,
    ) -> list[str]:
        """Construct the full ``aider`` invocation.

        The default command uses ``--no-auto-commits`` and ``--yes-always``
        so that aider runs non-interactively.  The user's message is passed
        via ``--message`` so aider processes it and exits.

        Parameters
        ----------
        message:
            The user prompt.
        cwd:
            Working directory (not directly used but available for overrides).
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
            "--no-auto-commits",
            "--yes-always",
            "--message", message,
        ]

        # Merge profile-level extra args
        cmd.extend(self._extra_args)

        # Merge runtime extra args
        if extra_args:
            cmd.extend(extra_args)

        logger.debug("aider command built: %s", cmd)
        return cmd

    def parse_output(self, stdout: str, stderr: str) -> tuple[str, str]:
        """Extract the last assistant response from aider output.

        Aider may emit a mix of status messages and the actual markdown
        response.  This method strips ANSI codes and attempts to isolate the
        substantive assistant reply.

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
        full_raw = stdout + stderr
        cleaned = strip_ansi(full_raw).strip()

        # Aider interleaves status lines and the actual response.
        # Try to extract the last meaningful block of text that looks like
        # a response (non-empty lines after the final divider/header line).
        lines = cleaned.splitlines()
        response_lines: list[str] = []
        found_response = False

        for line in lines:
            stripped = line.strip()
            if not stripped:
                if found_response:
                    # Preserve blank lines inside the response body.
                    response_lines.append("")
                continue

            # Skip common aider status / divider lines.
            if re.match(r"^(=+|-+|\s*\[.*?\]\s*)$", stripped):
                if found_response:
                    # A divider after we've already been capturing
                    # likely marks the end of the response — stop.
                    break
                continue

            # Lines that look like file-edit annotations
            if re.match(r"^(Creating|Applying|Editing|Committing)\b", stripped, re.IGNORECASE):
                continue

            found_response = True
            response_lines.append(stripped)

        # If heuristic didn't capture anything, fall back to the full cleaned text.
        clean_response = "\n".join(response_lines).strip() if response_lines else cleaned

        # Remove trailing whitespace per-line
        clean_response = "\n".join(
            line.rstrip() for line in clean_response.splitlines()
        ).strip()

        return clean_response, full_raw

    # ------------------------------------------------------------------
    # Overrides
    # ------------------------------------------------------------------

    def supports_streaming(self) -> bool:
        """Aider is request–response; streaming is not supported.

        Returns
        -------
        bool
            Always ``False``.
        """
        return False

    def get_initial_prompt_args(self) -> list[str]:
        """Return model-selection arguments if a model is configured.

        Returns
        -------
        list[str]
            ``["--model", "<model>"]`` if a model is set, otherwise ``[]``.
        """
        if self._model:
            return ["--model", self._model]
        return []