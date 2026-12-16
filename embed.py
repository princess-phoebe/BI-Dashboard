"""Embed a built dashboard in a host page as an ``<iframe>``.

The dashboard is one self-contained HTML document. A host platform shows it inside an
``<iframe>``, and a few attributes of that iframe decide whether everything in the
dashboard works:

* **A fixed height.** The iframe must be as tall as the visible area and must *not*
  grow with its content, so that the dashboard scrolls inside the iframe. Only then can
  the menu stay in view while the page scrolls.
* **Scripts.** All charts are drawn by the JavaScript inside the file.
* **Downloads.** "Download to Excel" saves a file.
* **Clipboard.** "Copy as image" writes a PNG to the clipboard. Browsers allow this only
  on a page served over HTTPS (or localhost); over plain HTTP the dashboard downloads
  the PNG as a file instead.
* **Same origin.** Lets the dashboard remember the viewer's dark / light choice.

``iframe_tag`` writes the tag with exactly these settings. Standard library only.

    from embed import iframe_tag

    html = dash.build()                       # the dashboard, as one HTML string
    tag = iframe_tag(html)                    # <iframe srcdoc="..." ...></iframe>
"""
from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Optional, Sequence, Union

__all__ = ["iframe_tag", "host_page", "SANDBOX_FULL", "SANDBOX_ISOLATED", "SANDBOX_WITH_PRINT"]

#: Everything the dashboard uses, and nothing else (no forms, pop-ups or top navigation).
SANDBOX_FULL: Sequence[str] = (
    "allow-scripts",        # the charts are drawn by JavaScript
    "allow-same-origin",    # remember the viewer's dark / light choice
    "allow-downloads",      # download to Excel (and the image, when the clipboard is blocked)
)

#: ``SANDBOX_FULL`` plus the permission to open the browser's print window, which the
#: "export to PDF" button (``DashboardBuilder(pdf_button=True)``) needs.
SANDBOX_WITH_PRINT: Sequence[str] = (*SANDBOX_FULL, "allow-modals")

#: A stricter set: the dashboard cannot reach the host page at all. The cost: the
#: viewer's dark / light choice is not remembered between visits.
SANDBOX_ISOLATED: Sequence[str] = ("allow-scripts", "allow-downloads")


def _css_size(value: Union[int, float, str], name: str) -> str:
    """``900`` -> ``"900px"``; a string is taken as CSS (``"100vh"``, ``"calc(100vh - 64px)"``)."""
    if isinstance(value, bool):
        raise ValueError(f"iframe_tag: {name} must be a number of pixels or a CSS length (got {value!r}).")
    if isinstance(value, (int, float)):
        if value <= 0:
            raise ValueError(f"iframe_tag: {name} must be positive (got {value!r}).")
        return f"{value:g}px"
    text = str(value).strip()
    if not text or any(ch in text for ch in ';"<>{}'):
        raise ValueError(f"iframe_tag: {name} is not a CSS length (got {value!r}).")
    return text


def iframe_tag(
    html: Optional[str] = None,
    *,
    src: Optional[str] = None,
    height: Union[int, float, str] = "100vh",
    width: Union[int, float, str] = "100%",
    title: str = "דשבורד",
    sandbox: Optional[Sequence[str]] = SANDBOX_FULL,
    element_id: Optional[str] = None,
) -> str:
    """Return the ``<iframe>`` tag that shows a dashboard inside a host page.

    Give the dashboard in one of two ways:

    * ``html``: the string returned by ``DashboardBuilder.build()``. It is placed in the
      iframe's ``srcdoc`` attribute, so the host page needs nothing but this tag.
    * ``src``: the address of the saved ``.html`` file, when the platform serves files
      (for example ``"/static/dashboard.html"``). The browser can then cache the file,
      and the user name can be set through the address: ``"dashboard.html?user=Name"``.

    Args:
        html: The dashboard document. Use this *or* ``src``.
        src: Address of the dashboard file. Use this *or* ``html``.
        height: Height of the iframe: pixels (``900``) or CSS (``"100vh"``). Make it the
            height of the visible area, so that the dashboard scrolls inside the iframe
            and its menu stays in view. If the host page has its own header above the
            iframe, subtract it: ``"calc(100vh - 64px)"``.
        width: Width of the iframe: pixels or CSS. The dashboard adapts to any width.
        title: Accessible name of the iframe (read by screen readers).
        sandbox: The permissions the dashboard gets. ``SANDBOX_FULL`` (default) is
            everything it uses; ``SANDBOX_ISOLATED`` is stricter (see its note);
            ``None`` leaves the attribute out, for platforms that add their own.
        element_id: Optional ``id`` attribute.

    Returns:
        The tag as a string, ready to be placed in the host page's HTML.
    """
    if (html is None) == (src is None):
        raise ValueError("iframe_tag: give exactly one of html (the document) or src (its address).")
    if html is not None and not str(html).strip():
        raise ValueError("iframe_tag: html is empty.")
    if sandbox is not None:
        tokens = [str(token).strip() for token in sandbox]
        if isinstance(sandbox, str) or any(not t or " " in t for t in tokens):
            raise ValueError("iframe_tag: sandbox must be a list of tokens, e.g. embed.SANDBOX_FULL.")
        if "allow-scripts" not in tokens:
            raise ValueError("iframe_tag: sandbox must include 'allow-scripts' (the charts are drawn by JavaScript).")

    style = f"display:block;width:{_css_size(width, 'width')};height:{_css_size(height, 'height')};border:0"
    attributes = []
    if element_id:
        attributes.append(f'id="{escape(element_id, quote=True)}"')
    attributes.append(f'title="{escape(title, quote=True)}"')
    if src is not None:
        attributes.append(f'src="{escape(str(src), quote=True)}"')
    else:
        # srcdoc holds the whole document; escaping keeps it one valid attribute value.
        attributes.append(f'srcdoc="{escape(str(html), quote=True)}"')
    attributes.append(f'style="{style}"')
    if sandbox is not None:
        attributes.append(f'sandbox="{" ".join(tokens)}"')
    # Lets "copy as image" use the clipboard when the dashboard is served from another origin.
    attributes.append('allow="clipboard-write"')
    return f"<iframe {' '.join(attributes)}></iframe>"


def host_page(iframe: str, title: str = "דשבורד") -> str:
    """A minimal host page around an iframe tag: no margins, so the iframe fills the window.

    Useful for trying the embedding locally, or when the platform asks for a full page.
    """
    return (
        '<!DOCTYPE html>\n<html lang="he" dir="rtl">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escape(title)}</title>\n"
        "<style>html,body{margin:0;height:100%;overflow:hidden}</style>\n"
        f"</head>\n<body>\n{iframe}\n</body>\n</html>\n"
    )


if __name__ == "__main__":
    # Try it: python embed.py output/dashboard_demo.html  ->  output/dashboard_demo_embedded.html
    import argparse

    parser = argparse.ArgumentParser(description="Wrap a built dashboard in a host page with an iframe.")
    parser.add_argument("dashboard", help="Path of the built dashboard .html file.")
    parser.add_argument("--output", help="Path of the host page to write.")
    parser.add_argument("--height", default="100vh", help='Iframe height, e.g. "100vh" or "calc(100vh - 64px)".')
    args = parser.parse_args()

    source = Path(args.dashboard)
    target = Path(args.output) if args.output else source.with_name(source.stem + "_embedded.html")
    target.write_text(host_page(iframe_tag(source.read_text(encoding="utf-8"), height=args.height)), encoding="utf-8")
    print(f"Host page written to: {target}")
