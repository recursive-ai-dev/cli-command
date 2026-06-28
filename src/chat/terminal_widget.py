"""Terminal-like output widget for streaming CLI output."""

from __future__ import annotations

import html as html_mod
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QPlainTextEdit,
    QScrollBar,
    QVBoxLayout,
    QWidget,
)

from src.theme import COLORS


class TerminalWidget(QWidget):
    """A read-only, auto-scrolling plain-text widget styled like a terminal.

    Suitable for displaying live streaming output from CLI tools.
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._max_lines: int = 10000

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._edit = QPlainTextEdit()
        self._edit.setReadOnly(True)
        self._edit.setFrameShape(QWidget.Shape.NoFrame)  # type: ignore[arg-type]
        self._edit.setFont(QFont("JetBrains Mono", 12))
        self._edit.setStyleSheet(
            f"""
            QPlainTextEdit {{
                background-color: {COLORS["crust"]};
                border: 1px solid {COLORS["surface0"]};
                border-radius: 6px;
                padding: 10px;
                color: {COLORS["subtext0"]};
            }}
            """
        )
        self._edit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)

        layout.addWidget(self._edit)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def append_line(self, text: str, color: Optional[str] = None) -> None:
        """Append a line of text.

        Parameters
        ----------
        text:
            The text to append (a trailing newline is added automatically).
        color:
            If provided, the text is wrapped in a ``<span>`` with the given
            CSS colour and inserted via ``appendHtml``.
        """
        if color:
            escaped = html_mod.escape(text)
            self._edit.appendHtml(
                f'<span style="color:{color}">{escaped}</span>'
            )
        else:
            self._edit.appendPlainText(text)

        self._trim_lines()
        self._scroll_to_bottom()

    def append_html(self, html: str) -> None:
        """Append raw HTML to the terminal."""
        self._edit.appendHtml(html)
        self._trim_lines()
        self._scroll_to_bottom()

    def clear(self) -> None:
        """Clear all terminal content."""
        self._edit.clear()

    def set_max_lines(self, n: int = 10000) -> None:
        """Set the maximum number of lines to keep.

        When the document exceeds this limit the oldest lines are removed.
        """
        self._max_lines = max(1, n)
        self._trim_lines()

    def get_all_text(self) -> str:
        """Return the full text content of the terminal."""
        return self._edit.toPlainText()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _scroll_to_bottom(self) -> None:
        sb: Optional[QScrollBar] = self._edit.verticalScrollBar()
        if sb is not None:
            sb.setValue(sb.maximum())

    def _trim_lines(self) -> None:
        doc = self._edit.document()
        if doc.blockCount() <= self._max_lines:
            return

        cursor = self._edit.textCursor()
        cursor.movePosition(cursor.MoveOperation.Start)
        lines_to_remove = doc.blockCount() - self._max_lines
        for _ in range(lines_to_remove):
            cursor.movePosition(
                cursor.MoveOperation.Down,
                cursor.MoveMode.KeepAnchor,
            )
        cursor.removeSelectedText()
        cursor.deleteChar()  # Remove the trailing newline left behind