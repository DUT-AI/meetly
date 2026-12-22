import html
import re

_MENTION_SPAN_RE = re.compile(
    r"<span\b[^>]*data-type=[\"']mention[\"'][^>]*>(.*?)</span>",
    re.IGNORECASE | re.DOTALL,
)
_DATA_LABEL_RE = re.compile(r"data-label=[\"']([^\"']+)[\"']", re.IGNORECASE)
_BLOCK_BREAK_RE = re.compile(
    r"</?(?:p|div|br|li|ul|ol|h[1-6]|blockquote|pre|tr|hr)\b[^>]*>",
    re.IGNORECASE,
)
_HTML_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")
_TRUNCATED_TIPTAP_TAG_RE = re.compile(
    r"</?(?:p|div|span|strong|em|b|i|u|s|a|ul|ol|li|br|img|code|pre|blockquote|h[1-6]|mark|sub|sup)\b[^>]*$",
    re.IGNORECASE,
)
_WHITESPACE_RE = re.compile(r"\s+")


def _replace_mention_span(match: re.Match[str]) -> str:
    full_tag = match.group(0)
    inner_text = _HTML_TAG_RE.sub("", match.group(1)).strip()
    if inner_text:
        return f" {inner_text} "
    label_match = _DATA_LABEL_RE.search(full_tag)
    if label_match:
        label = label_match.group(1).strip()
        if label:
            return f" @{label.lstrip('@')} "
    return " "


def _replace_truncated_tag(match: re.Match[str]) -> str:
    return "..." if match.group(0).rstrip().endswith("...") else ""


def html_to_plain_text(value: str, max_length: int | None = None) -> str:
    """Convert TipTap / rich-text HTML into clean single-line plain text for notifications."""
    if not value:
        return ""

    text = _MENTION_SPAN_RE.sub(_replace_mention_span, value)
    text = _BLOCK_BREAK_RE.sub(" ", text)
    text = _HTML_TAG_RE.sub("", text)
    text = _TRUNCATED_TIPTAP_TAG_RE.sub(_replace_truncated_tag, text)
    text = html.unescape(text)
    text = _WHITESPACE_RE.sub(" ", text).strip()

    if max_length is not None and len(text) > max_length:
        return text[:max_length].rstrip() + "..."
    return text
