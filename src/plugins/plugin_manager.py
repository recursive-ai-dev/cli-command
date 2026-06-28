"""
Plugin loader and manager.

Discovers, loads, and manages the lifecycle of plugins that implement
:class:`~plugins.plugin_api.Plugin`.  Plugin directories are read from the
application settings (``plugins.plugin_dirs``) together with a bundled
directory at ``config/plugins/``.

The manager is designed to be safe: a broken plugin never crashes the
host application — errors are logged and the plugin is skipped.
"""

from __future__ import annotations

import importlib.util
import logging
import sys
from pathlib import Path
from typing import Any

from src.config.settings import Settings
from src.plugins.plugin_api import Plugin

logger = logging.getLogger(__name__)

# Hooks where the first non-None return value should short-circuit.
_CHAIN_OF_RESPONSIBILITY_HOOKS = frozenset(
    {
        "on_message_sent",
        "on_message_received",
        "on_before_cli_run",
    }
)


class PluginManager:
    """Discover, load, and orchestrate plugins.

    Parameters
    ----------
    settings:
        The application :class:`~config.settings.Settings` instance.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        # name → Plugin instance for *all* discovered plugins
        self._plugins: dict[str, Plugin] = {}
        # name → Plugin instance for *enabled/loaded* plugins only
        self._active: dict[str, Plugin] = {}
        # Cache: plugin_name → (module_name, file_path) so we can reload
        self._discovery_map: dict[str, tuple[str, Path]] = {}

    # --------------------------------------------------------- discovery

    def discover_plugins(self) -> None:
        """Scan plugin directories and catalogue available plugins.

        This populates ``_discovery_map`` but does **not** load or
        instantiate any plugins.  Call :meth:`enable_plugin` afterwards
        to activate the ones you need.
        """
        self._discovery_map.clear()

        search_dirs = self._collect_search_dirs()
        for directory in search_dirs:
            if not directory.is_dir():
                logger.debug("Plugin directory does not exist: %s", directory)
                continue
            self._scan_directory(directory)

        logger.info(
            "Discovered %d plugin(s): %s",
            len(self._discovery_map),
            ", ".join(sorted(self._discovery_map)),
        )

    def _collect_search_dirs(self) -> list[Path]:
        """Return the list of directories to scan for plugins."""
        dirs: list[Path] = []

        # Bundled plugins shipped with the application
        bundled = Path(__file__).resolve().parent.parent.parent / "config" / "plugins"
        dirs.append(bundled)

        # User-configured plugin directories from settings
        user_dirs = self._settings.get("plugins.plugin_dirs", [])
        for d in user_dirs:
            dirs.append(Path(d).expanduser())

        return dirs

    def _scan_directory(self, directory: Path) -> None:
        """Walk *directory* looking for loadable plugin modules."""
        for entry in sorted(directory.iterdir()):
            if entry.is_file() and entry.suffix == ".py":
                self._try_discover_file(entry)
            elif entry.is_dir() and (entry / "__init__.py").is_file():
                self._try_discover_package(entry)

    def _try_discover_file(self, path: Path) -> None:
        """Attempt to load *path* as a single-file plugin module."""
        try:
            mod = self._import_plugin_from_path(path)
            plugin_instance = self._extract_plugin(mod, path)
            if plugin_instance is not None:
                name = plugin_instance.name
                if name not in self._discovery_map:
                    self._discovery_map[name] = (mod.__name__, path)
                    self._plugins[name] = plugin_instance
        except Exception:
            logger.exception("Failed to discover plugin from %s", path)

    def _try_discover_package(self, package_dir: Path) -> None:
        """Attempt to load *package_dir* as a Python package plugin."""
        init_path = package_dir / "__init__.py"
        try:
            mod = self._import_plugin_from_path(init_path)
            plugin_instance = self._extract_plugin(mod, init_path)
            if plugin_instance is not None:
                name = plugin_instance.name
                if name not in self._discovery_map:
                    self._discovery_map[name] = (mod.__name__, init_path)
                    self._plugins[name] = plugin_instance
        except Exception:
            logger.exception("Failed to discover plugin package at %s", package_dir)

    @staticmethod
    def _extract_plugin(module: Any, path: Path) -> Plugin | None:
        """Return the ``plugin`` global from *module* if it's a Plugin."""
        plugin_instance = getattr(module, "plugin", None)
        if plugin_instance is None:
            return None
        if not isinstance(plugin_instance, type):
            # It's already an instance — accept it if it's a Plugin
            if isinstance(plugin_instance, Plugin):
                return plugin_instance
            logger.warning(
                "module %s: 'plugin' is not a Plugin instance — skipping",
                path,
            )
            return None
        if not issubclass(plugin_instance, Plugin):
            logger.warning(
                "module %s: 'plugin' class does not extend Plugin — skipping",
                path,
            )
            return None
        # It's a class — instantiate it
        return plugin_instance()

    # --------------------------------------------------------- loading

    def load_plugin(self, plugin_name: str) -> bool:
        """Import, instantiate, and call ``on_load`` for *plugin_name*.

        Returns
        -------
        bool
            ``True`` if the plugin was loaded successfully.
        """
        if plugin_name in self._active:
            logger.debug("Plugin %r is already active", plugin_name)
            return True

        plugin_instance = self._plugins.get(plugin_name)
        if plugin_instance is None:
            logger.error("Unknown plugin: %r", plugin_name)
            return False

        try:
            app_context = self._build_app_context()
            plugin_instance.on_load(app_context)
            self._active[plugin_name] = plugin_instance
            logger.info("Loaded plugin %r v%s", plugin_name, plugin_instance.version)
            return True
        except Exception:
            logger.exception("Failed to load plugin %r", plugin_name)
            return False

    def unload_plugin(self, plugin_name: str) -> bool:
        """Call ``on_unload`` and remove *plugin_name* from active set.

        Returns
        -------
        bool
            ``True`` if the plugin was successfully unloaded.
        """
        plugin_instance = self._active.pop(plugin_name, None)
        if plugin_instance is None:
            logger.debug("Plugin %r is not active — nothing to unload", plugin_name)
            return True

        try:
            plugin_instance.on_unload()
            logger.info("Unloaded plugin %r", plugin_name)
            return True
        except Exception:
            logger.exception("Error while unloading plugin %r", plugin_name)
            return False

    # ------------------------------------------------- enable / disable

    def enable_plugin(self, name: str) -> bool:
        """Enable a plugin by name and persist the preference.

        Returns ``True`` on success.
        """
        # Update the enabled-plugins list in settings
        enabled = self._get_enabled_list()
        if name not in enabled:
            enabled.append(name)
            self._settings.set("plugins.enabled", enabled)

        return self.load_plugin(name)

    def disable_plugin(self, name: str) -> bool:
        """Disable a plugin by name and persist the preference.

        Returns ``True`` on success.
        """
        ok = self.unload_plugin(name)

        enabled = self._get_enabled_list()
        if name in enabled:
            enabled.remove(name)
            self._settings.set("plugins.enabled", enabled)

        return ok

    # ------------------------------------------------- queries

    def get_plugin(self, name: str) -> Plugin | None:
        """Return the active :class:`Plugin` instance, or ``None``."""
        return self._active.get(name)

    def active_plugins(self) -> list[Plugin]:
        """Return a list of all currently active (loaded) plugins."""
        return list(self._active.values())

    def discovered_plugins(self) -> list[str]:
        """Return names of all discovered (but not necessarily loaded) plugins."""
        return sorted(self._discovery_map.keys())

    # ------------------------------------------------- hook dispatch

    def fire_hook(self, hook_name: str, *args: Any, **kwargs: Any) -> Any:
        """Invoke *hook_name* on every active plugin.

        For hooks in the *chain-of-responsibility* set
        (``on_message_sent``, ``on_message_received``, ``on_before_cli_run``)
        the first plugin returning a non-``None`` value short-circuits and
        that value is returned immediately.

        For all other hooks the method collects and returns a list of all
        return values (empty list if no plugin implements the hook).

        Parameters
        ----------
        hook_name:
            The method name to call on each plugin (e.g. ``"on_project_opened"``).
        *args, **kwargs:
            Forwarded to the plugin hook method.
        """
        use_chain = hook_name in _CHAIN_OF_RESPONSIBILITY_HOOKS

        if use_chain:
            for plugin in self._active.values():
                method = getattr(plugin, hook_name, None)
                if method is None or not callable(method):
                    continue
                try:
                    result = method(*args, **kwargs)
                    if result is not None:
                        return result
                except Exception:
                    logger.exception(
                        "Hook %r raised in plugin %r",
                        hook_name,
                        plugin.name,
                    )
            return None
        else:
            results: list[Any] = []
            for plugin in self._active.values():
                method = getattr(plugin, hook_name, None)
                if method is None or not callable(method):
                    continue
                try:
                    result = method(*args, **kwargs)
                    results.append(result)
                except Exception:
                    logger.exception(
                        "Hook %r raised in plugin %r",
                        hook_name,
                        plugin.name,
                    )
            return results

    # ------------------------------------------------- bulk enable

    def load_enabled_plugins(self, app_context_override: dict | None = None) -> None:
        """Convenience: discover, then load all plugins marked as enabled.

        This is typically called once at application startup.
        """
        self.discover_plugins()
        for name in self._get_enabled_list():
            self.load_plugin(name)

    # ------------------------------------------------- internals

    def _get_enabled_list(self) -> list[str]:
        """Return the ``plugins.enabled`` setting as a list of names."""
        return list(self._settings.get("plugins.enabled", []))

    def _build_app_context(self) -> dict[str, Any]:
        """Build the *app_context* dict passed to ``Plugin.on_load``.

        Note: ``project_manager`` and ``main_window`` start as ``None``
        and are populated later via :meth:`set_app_context_key`.
        """
        return {
            "settings": self._settings,
            "project_manager": None,
            "cli_manager": None,
            "main_window": None,
        }

    def set_app_context_key(self, key: str, value: Any) -> None:
        """Update a key in the app context and re-notify active plugins.

        This is useful when services become available after the initial
        plugin load (e.g. the main window is created).
        """
        for plugin in self._active.values():
            try:
                # Re-call on_load with the updated context so plugins
                # that were loaded early can pick up late-arriving refs.
                # Plugins that already cached the old value should check
                # for updates in on_load.
                ctx = self._build_app_context()
                ctx[key] = value
                plugin.on_load(ctx)
            except Exception:
                logger.exception(
                    "Error re-notifying plugin %r of context update",
                    plugin.name,
                )

    @staticmethod
    def _import_plugin_from_path(path: Path) -> Any:
        """Dynamically import a Python file via ``importlib``.

        Parameters
        ----------
        path:
            Path to a ``.py`` file (e.g. ``__init__.py`` for packages).

        Returns
        -------
        module
            The imported module object.

        Raises
        ------
        ImportError
            If the file cannot be imported.
        """
        resolved = path.resolve()
        # Derive a unique module name to avoid collisions in sys.modules
        # when two plugins happen to share a filename (e.g. ``plugin.py``).
        module_name = f"_ai_cli_chat_plugin_{resolved.name.replace('.', '_')}_{id(resolved)}"

        spec = importlib.util.spec_from_file_location(module_name, str(resolved))
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot create module spec for {resolved}")

        module = importlib.util.module_from_spec(spec)
        # Make the module importable (plugins may import siblings)
        sys.modules[module_name] = module

        try:
            spec.loader.exec_module(module)
        except Exception:
            # Clean up the partially-loaded module
            sys.modules.pop(module_name, None)
            raise

        return module