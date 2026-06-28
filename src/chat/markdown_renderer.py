"""Renders markdown to styled HTML for display in QTextBrowser."""

from __future__ import annotations

import html as html_mod

import markdown

from src.theme import COLORS


def render_markdown(text: str) -> str:
    """Convert *text* to a fully-styled dark-theme HTML document.

    The returned string is a complete HTML document suitable for
    ``QTextBrowser.setHtml()`` with inline CSS that matches the
    Catppuccin Mocha / VS Code dark palette.
    """
    if not text:
        return ""

    # Convert markdown → HTML body fragment
    body_html: str = markdown.markdown(
        text,
        extensions=["fenced_code", "codehilite", "tables", "nl2br"],
    )

    css = _build_css()
    full_html = f"""\
<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>{css}</style></head>
<body style="margin:0; padding:0;">
{body_html}
</body>
</html>"""
    return full_html


def _build_css() -> str:
    """Return an inline CSS stylesheet for the dark theme."""
    return f"""
body {{
    color: {COLORS["text"]};
    font-family: 'JetBrains Mono', 'Fira Code', 'Noto Sans Mono', monospace;
    font-size: 13px;
    line-height: 1.6;
    background: transparent;
}}

/* ── Paragraphs ─────────────────────────────────────────── */
p {{
    color: {COLORS["text"]};
    line-height: 1.6;
    margin: 4px 0;
}}

/* ── Headings ───────────────────────────────────────────── */
h1 {{ color: {COLORS["text"]}; font-size: 1.6em; font-weight: bold; margin: 12px 0 6px; }}
h2 {{ color: {COLORS["text"]}; font-size: 1.4em; font-weight: bold; margin: 10px 0 5px; }}
h3 {{ color: {COLORS["text"]}; font-size: 1.25em; font-weight: bold; margin: 8px 0 4px; }}
h4 {{ color: {COLORS["text"]}; font-size: 1.1em; font-weight: bold; margin: 6px 0 3px; }}
h5 {{ color: {COLORS["text"]}; font-size: 1.0em; font-weight: bold; margin: 5px 0 2px; }}
h6 {{ color: {COLORS["text"]}; font-size: 0.9em; font-weight: bold; margin: 4px 0 2px; }}

/* ── Bold / Italic ──────────────────────────────────────── */
strong, b {{ color: {COLORS["text"]}; font-weight: bold; }}
em, i {{ color: {COLORS["subtext1"]}; font-style: italic; }}

/* ── Links ──────────────────────────────────────────────── */
a {{
    color: {COLORS["blue"]};
    text-decoration: none;
}}
a:hover {{
    text-decoration: underline;
}}

/* ── Code blocks ────────────────────────────────────────── */
pre {{
    background-color: {COLORS["crust"]};
    border: 1px solid {COLORS["surface0"]};
    border-radius: 6px;
    padding: 12px;
    margin: 8px 0;
    overflow-x: auto;
    font-family: 'JetBrains Mono', 'Fira Code', 'Noto Sans Mono', monospace;
    color: {COLORS["text"]};
}}
pre code {{
    background: none;
    padding: 0;
    color: {COLORS["text"]};
}}

/* ── Inline code ────────────────────────────────────────── */
code {{
    background-color: {COLORS["surface0"]};
    color: {COLORS["yellow"]};
    padding: 1px 5px;
    border-radius: 3px;
    font-family: 'JetBrains Mono', 'Fira Code', 'Noto Sans Mono', monospace;
    font-size: 0.92em;
}}

/* ── Blockquotes ────────────────────────────────────────── */
blockquote {{
    border-left: 3px solid {COLORS["blue"]};
    color: {COLORS["subtext0"]};
    padding-left: 12px;
    margin: 8px 0;
}}

/* ── Tables ─────────────────────────────────────────────── */
table {{
    border-collapse: collapse;
    border: 1px solid {COLORS["surface0"]};
    width: 100%;
    margin: 8px 0;
}}
th {{
    background-color: {COLORS["mantle"]};
    color: {COLORS["text"]};
    padding: 8px 12px;
    border: 1px solid {COLORS["surface0"]};
    text-align: left;
    font-weight: bold;
}}
td {{
    padding: 8px 12px;
    border: 1px solid {COLORS["surface0"]};
    color: {COLORS["text"]};
}}

/* ── Lists ──────────────────────────────────────────────── */
ul, ol {{
    color: {COLORS["text"]};
    padding-left: 24px;
    margin: 4px 0;
}}
li {{
    margin: 2px 0;
}}
ul ul, ol ol, ul ol, ol ul {{
    margin: 2px 0;
}}

/* ── Horizontal rules ──────────────────────────────────── */
hr {{
    border: none;
    border-top: 1px solid {COLORS["surface0"]};
    margin: 12px 0;
}}

/* ── Images ─────────────────────────────────────────────── */
img {{
    max-width: 100%;
    border-radius: 6px;
}}
"""