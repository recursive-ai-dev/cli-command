"""
Project management layer.

Provides :class:`ProjectManager` — the single point of contact for adding,
removing, querying, and persisting the user's list of projects.  Each
project entry is stored inside the global :class:`~src.config.settings.Settings`
object under the ``projects`` key.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config.project_config import ProjectConfig
from src.config.settings import Settings

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


class ProjectManager:
    """CRUD helper for the project list kept in *settings*.

    Parameters
    ----------
    settings:
        The application-wide :class:`~src.config.settings.Settings`
        instance used for persistence.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._config_cache: dict[str, ProjectConfig] = {}

    # -------------------------------------------------------------- create

    def add_project(self, path: str, name: str | None = None) -> dict[str, str]:
        """Add a project to the persistent settings and return its data dict.

        If a project with the same *path* already exists it is returned
        unchanged rather than duplicated.

        Parameters
        ----------
        path:
            Absolute path to the project directory.
        name:
            Human-readable display name.  Defaults to the folder's base
            name when ``None``.

        Returns
        -------
        dict
            ``{"id": str, "name": str, "path": str, "added_at": str}``
        """
        # Deduplicate by path
        for proj in self._settings.projects:
            if proj.get("path") == path:
                logger.debug("Project at %s already registered (id=%s).", path, proj.get("id"))
                return proj

        project_id = uuid.uuid4().hex
        display_name = name or Path(path).name

        now = _now_iso()
        project: dict[str, str] = {
            "id": project_id,
            "name": display_name,
            "path": path,
            "added_at": now,
            "last_opened": now,
        }

        projects = list(self._settings.projects)
        projects.append(project)
        self._settings.projects = projects

        # Ensure a ProjectConfig directory exists on disk
        try:
            ProjectConfig(path)
        except OSError as exc:
            logger.warning("Could not create ProjectConfig for %s: %s", path, exc)

        logger.info("Added project '%s' at %s (id=%s)", display_name, path, project_id)
        return project

    # --------------------------------------------------------------- read

    def get_project(self, project_id: str) -> dict[str, Any] | None:
        """Look up a project by its unique ID.

        Returns
        -------
        dict | None
            The full project dict, or ``None`` if not found.
        """
        for proj in self._settings.projects:
            if proj.get("id") == project_id:
                return proj
        return None

    def get_all_projects(self) -> list[dict[str, Any]]:
        """Return a shallow copy of all registered projects."""
        return list(self._settings.projects)

    def get_active(self) -> dict[str, Any] | None:
        """Return the currently active project dict, or ``None``."""
        active_id = self._settings.active_project_id
        if active_id is None:
            return None
        return self.get_project(active_id)

    # --------------------------------------------------------------- delete

    def remove_project(self, project_id: str) -> None:
        """Remove a project from the persistent list.

        Silently succeeds if *project_id* does not exist.  If the removed
        project was the active one, ``active_project_id`` is cleared.
        """
        projects = self._settings.projects
        original_len = len(projects)
        self._settings.projects = [p for p in projects if p.get("id") != project_id]

        if len(self._settings.projects) != original_len:
            logger.info("Removed project id=%s", project_id)

            # Clear active if it was this project
            if self._settings.active_project_id == project_id:
                self._settings.active_project_id = None

            # Evict from the ProjectConfig cache
            self._config_cache.pop(project_id, None)

    # --------------------------------------------------------- active state

    def set_active(self, project_id: str | None) -> None:
        """Set the globally active project.

        Also bumps ``last_opened`` on the project so the sidebar can show
        recently-used ordering.
        """
        self._settings.active_project_id = project_id

        if project_id is not None:
            proj = self.get_project(project_id)
            if proj is not None:
                projects = list(self._settings.projects)
                for p in projects:
                    if p.get("id") == project_id:
                        p["last_opened"] = _now_iso()
                        break
                self._settings.projects = projects

    # ------------------------------------------------ per-project config

    def get_project_config(self, project_id: str) -> ProjectConfig | None:
        """Return (or create) the :class:`ProjectConfig` for a project.

        Results are cached for the lifetime of this manager instance.

        Returns
        -------
        ProjectConfig | None
            ``None`` if *project_id* cannot be resolved to a valid path.
        """
        if project_id in self._config_cache:
            return self._config_cache[project_id]

        proj = self.get_project(project_id)
        if proj is None:
            return None

        path = proj.get("path")
        if not path:
            return None

        try:
            config = ProjectConfig(path)
            self._config_cache[project_id] = config
            return config
        except OSError as exc:
            logger.warning(
                "Could not load ProjectConfig for id=%s path=%s: %s",
                project_id,
                path,
                exc,
            )
            return None