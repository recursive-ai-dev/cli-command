"""Central manager for all CLI integrations.

:class:`CLIManager` is the single entry-point for the rest of the application
to discover, instantiate, configure, and execute the various AI coding
assistant CLIs (aider, claude, codex, gemini, cursor-agent).

Typical usage::

    from src.config.settings import settings
    manager = CLIManager(settings)

    installed = manager.detect_installed()
    for name, cli in installed.items():
        print(f"{cli.display_name}: {cli.description}")
"""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import threading
from typing import Any, Callable

from .cli_base import CLIBase
from .aider import AiderCLI
from .claude_code import ClaudeCodeCLI
from .codex_cli import CodexCLI
from .gemini_cli import GeminiCLI
from .cursor_agent import CursorAgentCLI

logger = logging.getLogger(__name__)

# Default timeout for CLI processes (5 minutes).
_DEFAULT_TIMEOUT_SECONDS: float = 300.0


class CLIManager:
    """Discovers, configures, and runs AI CLI integrations.

    Parameters
    ----------
    settings:
        The application :class:`~src.config.settings.Settings` singleton (or
        any compatible instance exposing ``cli_profiles``).
    """

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self, settings: Any) -> None:
        """Initialise the manager and register all built-in CLI integrations.

        Parameters
        ----------
        settings:
            Application settings instance with a ``cli_profiles`` property.
        """
        self._settings = settings

        # Registry: CLI name -> class (not instance).
        self._registry: dict[str, type[CLIBase]] = {
            AiderCLI.name: AiderCLI,
            ClaudeCodeCLI.name: ClaudeCodeCLI,
            CodexCLI.name: CodexCLI,
            GeminiCLI.name: GeminiCLI,
            CursorAgentCLI.name: CursorAgentCLI,
        }

        # Instance cache so we don't re-create CLIs on every call.
        self._instance_cache: dict[str, CLIBase] = {}

        # Running process tracking.
        self._running_process: subprocess.Popen[str] | None = None
        self._running_thread: threading.Thread | None = None
        self._lock: threading.Lock = threading.Lock()

    # ------------------------------------------------------------------
    # Registry / discovery
    # ------------------------------------------------------------------

    def detect_installed(self) -> dict[str, CLIBase]:
        """Scan the registry and return instances for every installed CLI.

        Each registered CLI is instantiated with its profile configuration
        (or an empty dict if no profile exists) and
        :meth:`CLIBase.is_installed` is called.

        Returns
        -------
        dict[str, CLIBase]
            Mapping of CLI name → instantiated :class:`CLIBase` for every
            CLI whose binary was found on ``$PATH``.
        """
        installed: dict[str, CLIBase] = {}
        for name, cls in self._registry.items():
            try:
                profile = self._get_profile_for(name)
                instance = cls(profile)
                if instance.is_installed():
                    installed[name] = instance
                    self._instance_cache[name] = instance
                    logger.info("Detected installed CLI: %s", name)
                else:
                    logger.debug("CLI not installed: %s", name)
            except Exception:
                logger.exception("Error detecting CLI '%s'", name)
        return installed

    def get_cli(self, name: str) -> CLIBase | None:
        """Return a cached or newly created CLI instance by name.

        Parameters
        ----------
        name:
            The CLI's machine-readable identifier (e.g. ``"aider"``).

        Returns
        -------
        CLIBase | None
            The CLI instance, or ``None`` if *name* is not in the registry.
        """
        if name in self._instance_cache:
            return self._instance_cache[name]

        cls = self._registry.get(name)
        if cls is None:
            logger.warning("Unknown CLI name requested: %s", name)
            return None

        profile = self._get_profile_for(name)
        try:
            instance = cls(profile)
            self._instance_cache[name] = instance
            return instance
        except Exception:
            logger.exception("Failed to instantiate CLI '%s'", name)
            return None

    # ------------------------------------------------------------------
    # Profile management
    # ------------------------------------------------------------------

    def get_all_profiles(self) -> dict[str, dict[str, Any]]:
        """Return the full CLI profiles mapping from settings.

        Returns
        -------
        dict[str, dict[str, Any]]
            Mapping of CLI name → profile configuration.
        """
        profiles = self._settings.cli_profiles
        if isinstance(profiles, dict):
            return dict(profiles)
        return {p.get("name", ""): p for p in profiles if isinstance(p, dict)}

    def update_profile(self, name: str, profile: dict) -> None:
        """Update (or create) a CLI profile in the settings store.

        If a profile with the given *name* already exists its contents are
        replaced with *profile*.  Otherwise a new entry is created.

        Parameters
        ----------
        name:
            CLI identifier (e.g. ``"aider"``).
        profile:
            New profile data (``command``, ``args``, ``env``, etc.).
        """
        profile = dict(profile)  # shallow copy
        profile["name"] = name

        profiles = self._settings.cli_profiles
        if isinstance(profiles, dict):
            profiles = dict(profiles)
        else:
            # Legacy list format — convert to dict first.
            profiles = {
                p.get("name", ""): p for p in profiles if isinstance(p, dict)
            }

        profiles[name] = profile
        self._settings.cli_profiles = profiles
        logger.info("Profile updated for CLI '%s'", name)

        # Invalidate instance cache so the next get_cli() picks up changes.
        self._instance_cache.pop(name, None)

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------

    def run_cli(
        self,
        cli_name: str,
        message: str,
        cwd: str,
        on_output: Callable[[str], None] | None = None,
        on_complete: Callable[[int, str, str], None] | None = None,
        timeout: float = _DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        """Run a CLI command in a background thread.

        Spawns :func:`subprocess.Popen`, reads stdout/stderr line-by-line,
        and invokes callbacks on the calling thread via the event loop.

        Parameters
        ----------
        cli_name:
            Name of the registered CLI to invoke.
        message:
            The user prompt / instruction.
        cwd:
            Working directory for the subprocess.
        on_output:
            Optional callback invoked for each line of output.  Signature:
            ``on_output(line: str)``.
        on_complete:
            Optional callback invoked when the process finishes.  Signature:
            ``on_complete(return_code: int, stdout: str, stderr: str)``.
        timeout:
            Maximum wall-clock time (seconds) before the process is killed.
            Defaults to 5 minutes.
        """
        # Refuse to start if something is already running.
        if self.is_running():
            logger.warning(
                "A CLI process is already running; call kill_running() first."
            )
            return

        cli = self.get_cli(cli_name)
        if cli is None:
            logger.error("Cannot run CLI '%s': not found in registry", cli_name)
            return

        try:
            cmd = cli.build_command(message, cwd)
        except Exception:
            logger.exception("Failed to build command for CLI '%s'", cli_name)
            return

        env = cli.get_env(cwd)

        def _worker() -> None:
            """Thread target that drives the subprocess."""
            proc: subprocess.Popen[str] | None = None
            stdout_lines: list[str] = []
            stderr_lines: list[str] = []

            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    bufsize=1,  # line-buffered
                    cwd=cwd,
                    env=env,
                    start_new_session=True,
                )

                with self._lock:
                    self._running_process = proc

                # Read stdout and stderr concurrently to prevent deadlock
                def _read_stream(stream, lines_list) -> None:
                    for raw_line in stream:
                        line = raw_line.rstrip("\n\r")
                        lines_list.append(line)
                        if on_output is not None:
                            try:
                                on_output(line)
                            except Exception:
                                logger.debug(
                                    "on_output callback raised", exc_info=True
                                )

                assert proc.stdout is not None
                assert proc.stderr is not None

                stdout_thread = threading.Thread(
                    target=_read_stream, args=(proc.stdout, stdout_lines)
                )
                stderr_thread = threading.Thread(
                    target=_read_stream, args=(proc.stderr, stderr_lines)
                )

                stdout_thread.start()
                stderr_thread.start()

                # Wait for process to finish
                return_code = proc.wait(timeout=timeout)

                # Wait for readers to finish reading the output
                stdout_thread.join(timeout=1.0)
                stderr_thread.join(timeout=1.0)

            except subprocess.TimeoutExpired:
                logger.warning(
                    "CLI '%s' timed out after %.1f seconds; killing.",
                    cli_name, timeout,
                )
                return_code = -1
                if proc is not None and proc.poll() is None:
                    self._kill_process(proc)

            except Exception:
                logger.exception("Error running CLI '%s'", cli_name)
                return_code = -1

            finally:
                stdout_text = "\n".join(stdout_lines)
                stderr_text = "\n".join(stderr_lines)

                with self._lock:
                    self._running_process = None

                if on_complete is not None:
                    try:
                        on_complete(return_code, stdout_text, stderr_text)
                    except Exception:
                        logger.debug(
                            "on_complete callback raised", exc_info=True
                        )

        thread = threading.Thread(
            target=_worker,
            name=f"cli-{cli_name}",
            daemon=True,
        )
        with self._lock:
            self._running_thread = thread
        thread.start()
        logger.info("Started CLI '%s' in background thread", cli_name)

    def kill_running(self) -> None:
        """Terminate the currently running CLI process (if any).

        Sends ``SIGKILL`` to the process group and waits briefly for the
        thread to finish.
        """
        with self._lock:
            proc = self._running_process
            thread = self._running_thread

        if proc is not None and proc.poll() is None:
            self._kill_process(proc)
            logger.info("Killed running CLI process (pid %s)", proc.pid)

        if thread is not None and thread.is_alive():
            thread.join(timeout=3.0)
            if thread.is_alive():
                logger.warning("CLI worker thread did not terminate promptly")

    def is_running(self) -> bool:
        """Return ``True`` if a CLI process is currently active.

        Returns
        -------
        bool
        """
        with self._lock:
            proc = self._running_process
        if proc is None:
            return False
        return proc.poll() is None

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_profile_for(self, name: str) -> dict[str, Any]:
        """Look up the profile dict for *name* in settings.

        Falls back to an empty dict when no profile exists.

        Parameters
        ----------
        name:
            CLI identifier.

        Returns
        -------
        dict[str, Any]
        """
        profiles = self._settings.cli_profiles
        if isinstance(profiles, dict):
            entry = profiles.get(name)
            if isinstance(entry, dict):
                return dict(entry)  # return a copy
            return {}
        # Legacy list format.
        for profile in profiles:
            if isinstance(profile, dict) and profile.get("name") == name:
                return dict(profile)
        return {}

    @staticmethod
    def _kill_process(proc: subprocess.Popen[str]) -> None:
        """Kill a process and its entire process group.

        Uses ``SIGKILL`` for reliability.  Falls back to ``proc.kill()``
        if the process-group approach fails.

        Parameters
        ----------
        proc:
            The running subprocess to terminate.
        """
        try:
            # Try to kill the whole process group (children too).
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (OSError, ProcessLookupError):
            # Fallback: kill just the main process.
            try:
                proc.kill()
            except (OSError, ProcessLookupError):
                pass