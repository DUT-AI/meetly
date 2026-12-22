from core.utils.html import html_to_plain_text


def test_strips_tiptap_html_and_preserves_mentions() -> None:
    raw = (
        '<p><span data-type="mention" data-id="u-1" data-label="Nguyễn Huynh">'
        "@Nguyễn Huynh</span> xem giúp mình <strong>phần này</strong> nhé</p>"
        "<p>Cảm ơn &amp; hẹn gặp!</p>"
    )
    assert (
        html_to_plain_text(raw)
        == "@Nguyễn Huynh xem giúp mình phần này nhé Cảm ơn & hẹn gặp!"
    )


def test_handles_empty_mention_span_with_data_label() -> None:
    raw = '<p><span data-type="mention" data-label="An"></span> kiểm tra giúp</p>'
    assert html_to_plain_text(raw) == "@An kiểm tra giúp"


def test_handles_truncated_legacy_notification_html() -> None:
    legacy = (
        '<p><span data-type="mention" data-id="u-1" data-label="Huy">@Huy</span> '
        'đã cập nhật <span data-type="mention" data-id="u-2" data-la...'
    )
    assert html_to_plain_text(legacy) == "@Huy đã cập nhật ..."


def test_preserves_plain_text_and_math_comparisons() -> None:
    plain = "Công việc: Kiểm tra 1 < 2 & 3 > 1 (cập nhật bởi Huy)"
    assert html_to_plain_text(plain) == plain


def test_truncates_plain_text_after_stripping_html() -> None:
    raw = "<p><strong>" + ("a" * 30) + "</strong></p>"
    assert html_to_plain_text(raw, max_length=10) == ("a" * 10) + "..."
