"""Individual message bubble widget for user and assistant messages."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QClipboard, QFont
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QPlainTextEdit,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from src.chat.markdown_renderer import render_markdown
from src.theme import COLORS


class MessageWidget(QWidget):
    """A single chat message bubble.

    Parameters
    ----------
    role:
        ``"user"`` or ``"assistant"``.
    content:
        The rendered / parsed message content (plain text for user,
        markdown for assistant).
    raw_output:
        Raw terminal output (only meaningful for assistant messages).
    cli_name:
        Name of the CLI tool that produced the response.
    timestamp:
        When the message was created.  Defaults to *now*.
    parent:
        Parent widget.
    """

    def __init__(
        self,
        role: str,
        content: str,
        raw_output: str = "",
        cli_name: str = "",
        timestamp: Optional[datetime] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)

        if timestamp is None:
            timestamp = datetime.now()

        self._role: str = role
        self._content: str = content
        self._raw_output: str = raw_output
        self._cli_name: str = cli_name
        self._timestamp: datetime = timestamp

        # Will be set during build
        self._text_browser: Optional[QTextBrowser] = None
        self._raw_edit: Optional[QPlainTextEdit] = None

        self._build_ui()

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    @property
    def role(self) -> str:
        return self._role

    @property
    def content(self) -> str:
        return self._content

    @content.setter
    def content(self, value: str) -> None:
        self._content = value
        if self._text_browser is not None:
            self._text_browser.setHtml(render_markdown(value))

    def append_content(self, chunk: str) -> None:
        """Append *chunk* to the existing content and re-render."""
        self._content += chunk
        if self._text_browser is not None:
            self._text_browser.setHtml(render_markdown(self._content))

    def get_text_browser(self) -> Optional[QTextBrowser]:
        """Return the internal QTextBrowser (for scrolling, etc.)."""
        return self._text_browser

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(6, 4, 6, 4)

        if self._role == "user":
            self._build_user_message(outer)
        elif self._role == "assistant":
            self._build_assistant_message(outer)
        else:
            # Fallback: plain label
            label = QLabel(self._content)
            label.setWordWrap(True)
            outer.addWidget(label)

    # -- User bubble ---------------------------------------------------

    def _build_user_message(self, outer: QHBoxLayout) -> None:
        outer.addStretch()

        bubble = QWidget()
        bubble.setObjectName("userMessage")
        bubble_layout = QVBoxLayout(bubble)
        bubble_layout.setContentsMargins(10, 10, 14, 10)
        bubble_layout.setSpacing(2)

        content_label = QLabel(self._content)
        content_label.setWordWrap(True)
        content_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        content_label.setObjectName("messageContent")
        bubble_layout.addWidget(content_label)

        ts_label = QLabel(self._timestamp.strftime("%H:%M:%S"))
        ts_label.setObjectName("messageTimestamp")
        ts_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom)
        bubble_layout.addWidget(ts_label)

        outer.addWidget(bubble, stretch=0)

    # -- Assistant bubble -----------------------------------------------

    def _build_assistant_message(self, outer: QHBoxLayout) -> None:
        bubble = QWidget()
        bubble.setObjectName("aiMessage")
        bubble_layout = QVBoxLayout(bubble)
        bubble_layout.setContentsMargins(12, 10, 16, 10)
        bubble_layout.setSpacing(6)

        # -- Header row ------------------------------------------------
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(8)

        header_label = QLabel(
            f"{self._cli_name}  \u2022  {self._timestamp.strftime('%H:%M:%S')}"
        )
        header_label.setObjectName("aiMessageHeader")
        header_row.addWidget(header_label, stretch=1)

        copy_btn = QPushButton("Copy")
        copy_btn.setFlat(True)
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.setFixedHeight(22)
        copy_btn.setStyleSheet(
            f"""
            QPushButton {{
                color: {COLORS["subtext0"]};
                border: none;
                background: none;
                font-size: 11px;
                padding: 0 6px;
            }}
            QPushButton:hover {{
                color: {COLORS["text"]};
            }}
            """
        )
        copy_btn.clicked.connect(self._copy_content)
        header_row.addWidget(copy_btn)

        bubble_layout.addLayout(header_row)

        # -- Markdown browser -------------------------------------------
        self._text_browser = QTextBrowser()
        self._text_browser.setObjectName("messageContent")
        self._text_browser.setOpenExternalLinks(True)
        self._text_browser.setReadOnly(True)
        self._text_browser.setFrameShape(
            QWidget.Shape.NoFrame  # type: ignore[arg-type]
        )
        self._text_browser.setStyleSheet("background: transparent; border: none;")
        self._text_browser.setHtml(render_markdown(self._content))
        bubble_layout.addWidget(self._text_browser, stretch=1)

        # -- Raw output toggle + area -----------------------------------
        if self._raw_output:
            toggle_btn = QPushButton("Show raw output")
            toggle_btn.setObjectName("rawTerminalToggle")
            toggle_btn.setFlat(True)
            toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            toggle_btn.setFixedHeight(22)

            self._raw_edit = QPlainTextEdit()
            self._raw_edit.setObjectName("rawTerminal")
            self._raw_edit.setReadOnly(True)
            self._raw_edit.setPlainText(self._raw_output)
            self._raw_edit.setVisible(False)

            toggle_btn.clicked.connect(
                lambda checked, btn=toggle_btn, edit=self._raw_edit: (
                    edit.setVisible(not edit.isVisible()),
                    btn.setText("Hide raw output" if edit.isVisible() else "Show raw output"),
                )
            )

            bubble_layout.addWidget(toggle_btn)
            bubble_layout.addWidget(self._raw_edit)

        outer.addWidget(bubble, stretch=0)
        outer.addStretch()

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _copy_content(self) -> None:
        clipboard = QClipboard()
        clipboard.setText(self._content)

    # ------------------------------------------------------------------
    # Size hints
    # ------------------------------------------------------------------

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        # Constrain maximum width so bubbles don't span the full width
        max_w = self.window().width() if self.window() else 900
        if self._role == "user":
            hint.setWidth(min(hint.width(), int(max_w * 0.8)))
        else:
            hint.setWidth(min(hint.width(), int(max_w * 0.9)))
        return hint