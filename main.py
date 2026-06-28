"""Application entry point.

Creates the ``QApplication``, loads the dark theme, instantiates the
:class:`MainWindow`, and starts the event loop.
"""

from __future__ import annotations

import logging
import os
import sys

# Ensure the project root is on sys.path so that ``src.*`` imports work
# regardless of the current working directory.
_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from PyQt6.QtWidgets import QApplication

from src.config.settings import Settings
from src.main_window import MainWindow
from src.theme import DARK_STYLE


def setup_logging() -> None:
    """Configure root logger to write to a log file and stderr."""
    log_dir = os.path.join(os.path.expanduser("~"), ".cache", "ai-cli-chat")
    os.makedirs(log_dir, exist_ok=True)

    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(
                os.path.join(log_dir, "app.log"), encoding="utf-8"
            ),
            logging.StreamHandler(sys.stderr),
        ],
    )


def main() -> None:
    setup_logging()
    logger = logging.getLogger(__name__)

    # Create the Qt application
    app = QApplication(sys.argv)
    app.setApplicationName("AI CLI Chat")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("ai-cli-chat")

    # Apply dark theme
    app.setStyleSheet(DARK_STYLE)

    # Load settings
    config_dir = os.path.join(os.path.expanduser("~"), ".config", "ai-cli-chat")
    settings = Settings(config_dir)

    logger.info("Starting AI CLI Chat v1.0.0")

    # Create and show the main window
    window = MainWindow(settings)
    window.show()

    # Run the event loop
    sys.exit(app.exec())


if __name__ == "__main__":
    main()