"""Main chat panel widget — message list, input area, and status bar."""

from __future__ import annotations

from typing import List, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeyEvent, QResizeEvent
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QPlainTextEdit,
    QScrollArea,
    QScrollBar,
    QVBoxLayout,
    QWidget,
)

from src.chat.message_widget import MessageWidget
from src.theme import COLORS


class ChatWidget(QWidget):
    """Full chat panel with message list, input box, and status bar.

    Signals
    -------
    message_sent(str):
        Emitted with the user's text when they hit *Ctrl+Enter* or click
        **Send**.
    stop_requested():
        Emitted when the user clicks the **Stop** button.
    """

    message_sent = pyqtSignal(str)
    stop_requested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._messages: List[MessageWidget] = []
        self._is_running: bool = False

        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # -- Scroll area for messages -----------------------------------
        self._scroll_area = QScrollArea()
        self._scroll_area.setObjectName("chatArea")
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setFrameShape(QWidget.Shape.NoFrame)  # type: ignore[arg-type]
        self._scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        # Container widget inside the scroll area
        self._messages_container = QWidget()
        self._messages_container.setObjectName("chatMessages")
        self._messages_layout = QVBoxLayout(self._messages_container)
        self._messages_layout.setContentsMargins(16, 16, 16, 16)
        self._messages_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._messages_layout.addStretch()

        self._scroll_area.setWidget(self._messages_container)
        root.addWidget(self._scroll_area, stretch=1)

        # -- Input area -------------------------------------------------
        input_area = QWidget()
        input_area.setObjectName("chatInputArea")
        input_layout = QVBoxLayout(input_area)
        input_layout.setContentsMargins(16, 12, 16, 8)
        input_layout.setSpacing(8)

        # Text input
        self._input_edit = QPlainTextEdit()
        self._input_edit.setObjectName("chatInput")
        self._input_edit.setPlaceholderText(
            "Type a message... (Ctrl+Enter to send)"
        )
        self._input_edit.setMinimumHeight(40)
        self._input_edit.setMaximumHeight(160)
        self._input_edit.setTabChangesFocus(True)
        input_layout.addWidget(self._input_edit, stretch=1)

        # Button row
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.addStretch()

        self._stop_button = QPushButton("Stop")
        self._stop_button.setObjectName("stopButton")
        self._stop_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._stop_button.setVisible(False)
        self._stop_button.clicked.connect(self.stop_requested.emit)
        btn_row.addWidget(self._stop_button)

        self._send_button = QPushButton("Send")
        self._send_button.setObjectName("sendButton")
        self._send_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._send_button.clicked.connect(self._on_send_clicked)
        btn_row.addWidget(self._send_button)

        input_layout.addLayout(btn_row)
        root.addWidget(input_area)

        # -- Status bar -------------------------------------------------
        status_row = QHBoxLayout()
        status_row.setContentsMargins(8, 0, 8, 0)
        status_row.setSpacing(6)

        self._status_dot = QLabel()
        self._status_dot.setObjectName("statusDot")
        self._status_dot.setFixedSize(8, 8)
        status_row.addWidget(self._status_dot)

        self._status_label = QLabel("Ready")
        self._status_label.setObjectName("statusBar")
        status_row.addWidget(self._status_label)
        status_row.addStretch()

        root.addLayout(status_row)

    # ------------------------------------------------------------------
    # Public API — messages
    # ------------------------------------------------------------------

    def add_user_message(self, content: str) -> MessageWidget:
        """Create and append a user message bubble, then scroll to bottom."""
        msg = MessageWidget(role="user", content=content)
        self._insert_message(msg)
        return msg

    def add_assistant_message(
        self,
        content: str,
        raw_output: str = "",
        cli_name: str = "",
    ) -> MessageWidget:
        """Create and append an assistant message bubble, then scroll to bottom."""
        msg = MessageWidget(
            role="assistant",
            content=content,
            raw_output=raw_output,
            cli_name=cli_name,
        )
        self._insert_message(msg)
        return msg

    def add_streaming_chunk(self, text: str) -> None:
        """Append *text* to the last assistant message (or create one)."""
        # Find the last assistant message
        if self._messages and self._messages[-1].role == "assistant":
            self._messages[-1].append_content(text)
        else:
            # No assistant message yet — create a placeholder
            self.add_assistant_message(content=text)

        self._scroll_to_bottom()

    def clear_chat(self) -> None:
        """Remove all message widgets."""
        for msg in self._messages:
            self._messages_layout.removeWidget(msg)
            msg.deleteLater()
        self._messages.clear()

    # ------------------------------------------------------------------
    # Public API — input
    # ------------------------------------------------------------------

    def get_input_text(self) -> str:
        """Return the current input text and clear the editor."""
        text = self._input_edit.toPlainText().strip()
        self._input_edit.clear()
        return text

    # ------------------------------------------------------------------
    # Public API — running state
    # ------------------------------------------------------------------

    def set_running(self, is_running: bool, cli_name: str = "") -> None:
        """Show / hide the stop button and update the status indicator."""
        self._is_running = is_running

        self._stop_button.setVisible(is_running)

        if is_running:
            self._status_dot.setStyleSheet(
                f"background-color: {COLORS['yellow']}; "
                f"border-radius: 4px; "
                f"width: 8px; height: 8px;"
            )
            label_text = f"Running {cli_name}..." if cli_name else "Running..."
        else:
            self._status_dot.setStyleSheet(
                f"background-color: {COLORS['green']}; "
                f"border-radius: 4px; "
                f"width: 8px; height: 8px;"
            )
            label_text = "Ready"

        self._status_label.setText(label_text)

    # ------------------------------------------------------------------
    # Key handling
    # ------------------------------------------------------------------

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Ctrl+Enter sends the message; plain Enter inserts a newline."""
        # Only intercept when the input edit has focus
        if self._input_edit.hasFocus():
            if (
                event.key() == Qt.Key.Key_Return
                or event.key() == Qt.Key.Key_Enter
            ):
                modifiers = event.modifiers()
                if modifiers & Qt.KeyboardModifier.ControlModifier:
                    self._on_send_clicked()
                    return
                # Default: let QPlainTextEdit handle Enter → newline
                super().keyPressEvent(event)
                return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _insert_message(self, msg: MessageWidget) -> None:
        """Insert a MessageWidget just above the trailing stretch."""
        # Count items: all messages + 1 stretch spacer
        count = self._messages_layout.count()
        insert_index = count - 1  # before the stretch
        self._messages_layout.insertWidget(insert_index, msg)
        self._messages.append(msg)
        self._scroll_to_bottom()

    def _on_send_clicked(self) -> None:
        text = self.get_input_text()
        if text:
            self.message_sent.emit(text)

    def _scroll_to_bottom(self) -> None:
        sb: Optional[QScrollBar] = self._scroll_area.verticalScrollBar()
        if sb is not None:
            sb.setValue(sb.maximum())