"""Dark theme stylesheet — VS Code-inspired palette for the entire application."""

DARK_STYLE = """
/* ── Global ─────────────────────────────────────────────── */
QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-family: 'JetBrains Mono', 'Fira Code', 'Noto Sans Mono', monospace;
    font-size: 13px;
}

QMainWindow {
    background-color: #1e1e2e;
}

/* ── Scrollbars ─────────────────────────────────────────── */
QScrollBar:vertical {
    background: #1e1e2e;
    width: 10px;
    border: none;
}
QScrollBar::handle:vertical {
    background: #45475a;
    min-height: 30px;
    border-radius: 5px;
}
QScrollBar::handle:vertical:hover {
    background: #585b70;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar:horizontal {
    background: #1e1e2e;
    height: 10px;
    border: none;
}
QScrollBar::handle:horizontal {
    background: #45475a;
    min-width: 30px;
    border-radius: 5px;
}
QScrollBar::handle:horizontal:hover {
    background: #585b70;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* ── Sidebar ────────────────────────────────────────────── */
#sidebar {
    background-color: #181825;
    border-right: 1px solid #313244;
}
#sidebarSection {
    padding: 6px 0;
}
#sidebarSectionTitle {
    color: #a6adc8;
    font-size: 11px;
    font-weight: bold;
    padding: 8px 14px 4px;
    text-transform: uppercase;
    letter-spacing: 1px;
}
#projectItem, #cliItem {
    padding: 6px 14px;
    border-radius: 4px;
    margin: 1px 6px;
    cursor: pointer;
}
#projectItem:hover, #cliItem:hover {
    background-color: #313244;
}
#projectItem[selected="true"], #cliItem[selected="true"] {
    background-color: #45475a;
    color: #cdd6f4;
}
#projectBadge {
    color: #a6adc8;
    font-size: 10px;
    padding: 1px 5px;
    border-radius: 8px;
    background-color: #313244;
}
#projectBadge[branch="true"] {
    color: #a6e3a1;
    background-color: rgba(166, 227, 161, 0.12);
}

/* ── Chat area ──────────────────────────────────────────── */
#chatArea {
    background-color: #1e1e2e;
    border: none;
}
#chatMessages {
    background-color: #1e1e2e;
    padding: 16px;
}
#chatInputArea {
    background-color: #181825;
    border-top: 1px solid #313244;
    padding: 12px 16px;
}
#chatInput {
    background-color: #11111b;
    border: 1px solid #45475a;
    border-radius: 8px;
    padding: 10px 14px;
    color: #cdd6f4;
    font-size: 13px;
    min-height: 40px;
    max-height: 160px;
}
#chatInput:focus {
    border-color: #89b4fa;
}
#chatInput::placeholder {
    color: #585b70;
}
#sendButton {
    background-color: #89b4fa;
    color: #1e1e2e;
    border: none;
    border-radius: 6px;
    padding: 8px 18px;
    font-weight: bold;
    font-size: 13px;
}
#sendButton:hover {
    background-color: #b4d0fb;
}
#sendButton:disabled {
    background-color: #45475a;
    color: #585b70;
}
#stopButton {
    background-color: #f38ba8;
    color: #1e1e2e;
    border: none;
    border-radius: 6px;
    padding: 8px 18px;
    font-weight: bold;
    font-size: 13px;
}
#stopButton:hover {
    background-color: #f5a0b8;
}

/* ── Message bubbles ────────────────────────────────────── */
#userMessage {
    background-color: #313244;
    border-radius: 12px;
    border-top-right-radius: 2px;
    padding: 10px 14px;
    margin: 6px 0;
    max-width: 80%;
    margin-left: auto;
}
#aiMessage {
    background-color: #1e1e2e;
    border: 1px solid #313244;
    border-radius: 12px;
    border-top-left-radius: 2px;
    padding: 12px 16px;
    margin: 6px 0;
    max-width: 90%;
}
#aiMessageHeader {
    color: #a6adc8;
    font-size: 11px;
    padding-bottom: 6px;
    border-bottom: 1px solid #313244;
    margin-bottom: 8px;
}
#messageTimestamp {
    color: #585b70;
    font-size: 10px;
}
#messageContent {
    color: #cdd6f4;
    line-height: 1.6;
}
#messageContent code {
    background-color: #313244;
    padding: 1px 5px;
    border-radius: 3px;
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-size: 12px;
    color: #f9e2af;
}
#messageContent pre {
    background-color: #11111b;
    border: 1px solid #313244;
    border-radius: 6px;
    padding: 12px;
    margin: 8px 0;
    overflow-x: auto;
}
#messageContent pre code {
    background: none;
    padding: 0;
    color: #cdd6f4;
}
#copyCodeBtn {
    background-color: #45475a;
    color: #cdd6f4;
    border: none;
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    position: absolute;
    top: 4px;
    right: 4px;
}
#copyCodeBtn:hover {
    background-color: #585b70;
}

/* ── Terminal raw output ────────────────────────────────── */
#rawTerminal {
    background-color: #11111b;
    border: 1px solid #313244;
    border-radius: 6px;
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-size: 12px;
    color: #a6adc8;
    padding: 10px;
    max-height: 200px;
}
#rawTerminalToggle {
    color: #89b4fa;
    font-size: 11px;
    border: none;
    background: none;
    padding: 4px 0;
    cursor: pointer;
}
#rawTerminalToggle:hover {
    color: #b4d0fb;
    text-decoration: underline;
}

/* ── Diff viewer ────────────────────────────────────────── */
#diffViewer {
    background-color: #1e1e2e;
    border: none;
}
#diffHeader {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 6px;
    padding: 8px 12px;
    color: #a6adc8;
    font-size: 12px;
}
#diffFileHeader {
    background-color: #181825;
    color: #89b4fa;
    padding: 6px 12px;
    font-weight: bold;
    font-size: 12px;
    border-bottom: 1px solid #313244;
}
#diffLineAdd {
    background-color: rgba(166, 227, 161, 0.10);
    color: #a6e3a1;
}
#diffLineRemove {
    background-color: rgba(243, 139, 168, 0.10);
    color: #f38ba8;
}
#diffLineContext {
    color: #6c7086;
}
#diffLineNumber {
    color: #585b70;
    user-select: none;
    padding: 0 8px 0 12px;
}

/* ── Buttons (general) ──────────────────────────────────── */
QPushButton {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 14px;
}
QPushButton:hover {
    background-color: #45475a;
    border-color: #585b70;
}
QPushButton:pressed {
    background-color: #585b70;
}

/* ── Inputs ─────────────────────────────────────────────── */
QLineEdit, QTextEdit, QPlainTextEdit {
    background-color: #11111b;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 10px;
    color: #cdd6f4;
    selection-background-color: #45475a;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border-color: #89b4fa;
}

/* ── ComboBox ───────────────────────────────────────────── */
QComboBox {
    background-color: #11111b;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 10px;
    color: #cdd6f4;
    min-width: 120px;
}
QComboBox:hover {
    border-color: #585b70;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #cdd6f4;
    margin-right: 8px;
}
QComboBox QAbstractItemView {
    background-color: #1e1e2e;
    border: 1px solid #313244;
    color: #cdd6f4;
    selection-background-color: #313244;
}

/* ── List widgets ───────────────────────────────────────── */
QListWidget {
    background-color: #181825;
    border: 1px solid #313244;
    border-radius: 6px;
    padding: 4px;
    outline: none;
}
QListWidget::item {
    padding: 6px 10px;
    border-radius: 4px;
    margin: 1px 0;
}
QListWidget::item:hover {
    background-color: #313244;
}
QListWidget::item:selected {
    background-color: #45475a;
    color: #cdd6f4;
}

/* ── Tab widget ─────────────────────────────────────────── */
QTabWidget::pane {
    border: 1px solid #313244;
    background-color: #1e1e2e;
    border-radius: 6px;
}
QTabBar::tab {
    background-color: #181825;
    color: #a6adc8;
    border: 1px solid #313244;
    border-bottom: none;
    padding: 8px 16px;
    margin-right: 2px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}
QTabBar::tab:selected {
    background-color: #1e1e2e;
    color: #cdd6f4;
    border-bottom: 2px solid #89b4fa;
}

/* ── Splitter ───────────────────────────────────────────── */
QSplitter::handle {
    background-color: #313244;
    width: 2px;
}
QSplitter::handle:hover {
    background-color: #585b70;
}

/* ── Menu ───────────────────────────────────────────────── */
QMenuBar {
    background-color: #181825;
    color: #cdd6f4;
    border-bottom: 1px solid #313244;
    padding: 2px;
}
QMenuBar::item {
    padding: 6px 12px;
    border-radius: 4px;
}
QMenuBar::item:selected {
    background-color: #313244;
}
QMenu {
    background-color: #1e1e2e;
    border: 1px solid #313244;
    border-radius: 6px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}
QMenu::item:selected {
    background-color: #313244;
}
QMenu::separator {
    height: 1px;
    background-color: #313244;
    margin: 4px 8px;
}

/* ── Dialog ─────────────────────────────────────────────── */
QDialog {
    background-color: #1e1e2e;
    border: 1px solid #313244;
    border-radius: 8px;
}
QDialogButtonBox QPushButton {
    min-width: 80px;
}
#dialogTitle {
    color: #cdd6f4;
    font-size: 16px;
    font-weight: bold;
    padding-bottom: 8px;
}
#dialogSubtitle {
    color: #a6adc8;
    font-size: 12px;
    padding-bottom: 16px;
}

/* ── Labels ─────────────────────────────────────────────── */
QLabel {
    color: #cdd6f4;
    background: transparent;
}
#labelSecondary {
    color: #a6adc8;
    font-size: 12px;
}
#labelAccent {
    color: #89b4fa;
}
#labelSuccess {
    color: #a6e3a1;
}
#labelWarning {
    color: #f9e2af;
}
#labelError {
    color: #f38ba8;
}

/* ── Group box ──────────────────────────────────────────── */
QGroupBox {
    border: 1px solid #313244;
    border-radius: 6px;
    margin-top: 12px;
    padding-top: 16px;
    color: #cdd6f4;
    font-weight: bold;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #a6adc8;
}

/* ── Check box ──────────────────────────────────────────── */
QCheckBox {
    color: #cdd6f4;
    spacing: 8px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #45475a;
    border-radius: 4px;
    background-color: #11111b;
}
QCheckBox::indicator:checked {
    background-color: #89b4fa;
    border-color: #89b4fa;
}

/* ── Spin box ───────────────────────────────────────────── */
QSpinBox {
    background-color: #11111b;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 4px 8px;
    color: #cdd6f4;
}

/* ── Status bar ─────────────────────────────────────────── */
#statusBar {
    background-color: #181825;
    border-top: 1px solid #313244;
    color: #a6adc8;
    font-size: 11px;
    padding: 2px 8px;
}
#statusDot {
    background-color: #a6e3a1;
    border-radius: 50%;
    width: 8px;
    height: 8px;
}
#statusDot[connected="false"] {
    background-color: #f38ba8;
}

/* ── Tooltips ───────────────────────────────────────────── */
QToolTip {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 12px;
}

/* ── Syntax highlight colors (Catppuccin Mocha) ─────────── */
.syntax-keyword    { color: #cba6f7; }
.syntax-string     { color: #a6e3a1; }
.syntax-number     { color: #fab387; }
.syntax-comment    { color: #6c7086; font-style: italic; }
.syntax-function   { color: #89b4fa; }
.syntax-class      { color: #f9e2af; }
.syntax-decorator  { color: #f9e2af; }
.syntax-operator   { color: #89dceb; }
.syntax-type       { color: #f9e2af; }
.syntax-variable   { color: #cdd6f4; }
.syntax-builtin    { color: #94e2d5; }
"""

# Accent colors used programmatically
COLORS = {
    "base":       "#1e1e2e",
    "surface0":   "#313244",
    "surface1":   "#45475a",
    "overlay0":   "#6c7086",
    "text":       "#cdd6f4",
    "subtext0":   "#a6adc8",
    "subtext1":   "#bac2de",
    "blue":       "#89b4fa",
    "green":      "#a6e3a1",
    "red":        "#f38ba8",
    "yellow":     "#f9e2af",
    "peach":      "#fab387",
    "mauve":      "#cba6f7",
    "teal":       "#94e2d5",
    "sky":        "#89dceb",
    "lavender":   "#b4befe",
    "crust":      "#11111b",
    "mantle":     "#181825",
}