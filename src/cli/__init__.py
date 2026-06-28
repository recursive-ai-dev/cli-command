"""AI CLI integration subsystem.

Provides:

* :class:`~.cli_base.CLIBase` — abstract base for all CLI wrappers.
* :func:`~.cli_base.strip_ansi` — shared ANSI-stripping helper.
* :class:`~.cli_manager.CLIManager` — central manager that discovers,
  configures, and executes all integrations.
* Concrete CLI classes: :class:`~.aider.AiderCLI`,
  :class:`~.claude_code.ClaudeCodeCLI`, :class:`~.codex_cli.CodexCLI`,
  :class:`~.gemini_cli.GeminiCLI`, :class:`~.cursor_agent.CursorAgentCLI`.
"""

from .cli_base import CLIBase, strip_ansi
from .cli_manager import CLIManager
from .aider import AiderCLI
from .claude_code import ClaudeCodeCLI
from .codex_cli import CodexCLI
from .gemini_cli import GeminiCLI
from .cursor_agent import CursorAgentCLI

__all__ = [
    "CLIBase",
    "CLIManager",
    "strip_ansi",
    "AiderCLI",
    "ClaudeCodeCLI",
    "CodexCLI",
    "GeminiCLI",
    "CursorAgentCLI",
]