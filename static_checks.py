"""Offline static-site QA: internal links, title, language, alt attributes."""
import argparse
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.issues = []
        self.links = []
        self.ids = set()
        self.lang = False
        self.title = ""
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html":
            self.lang = bool((attrs.get("lang") or "").strip())
        if tag == "title":
            self.in_title = True
        if tag == "img" and "alt" not in attrs:
            self.issues.append("image missing alt attribute")
        if "id" in attrs:
            ident = attrs["id"]
            if ident in self.ids:
                self.issues.append(f"duplicate id: {ident}")
            self.ids.add(ident)
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data

def audit(root):
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError("Expected an existing site directory")
    pages = {}
    for file in sorted(root.rglob("*.html")):
        if file.is_symlink() or not file.is_file() or not file.resolve().is_relative_to(root):
            continue
        parser = Page()
        parser.feed(file.read_text(encoding="utf-8"))
        pages[file.resolve()] = parser
    results = []
    for path, page in pages.items():
        def report(message):
            results.append({"file": str(path.relative_to(root)), "issue": message})
        for issue in page.issues:
            report(issue)
        if not page.lang:
            report("missing html language")
        if not page.title.strip():
            report("missing page title")
        for href in page.links:
            try:
                link = urlsplit(href)
            except ValueError:
                report(f"invalid link: {href}")
                continue
            if link.scheme or link.netloc:
                continue
            raw_path = unquote(link.path)
            try:
                target = ((root / raw_path.lstrip("/")) if raw_path.startswith("/") else (path.parent / raw_path)).resolve() if raw_path else path
                if target.is_dir():
                    target = (target / "index.html").resolve()
            except (OSError, ValueError, RuntimeError):
                report(f"invalid link: {href}")
                continue
            if not target.is_relative_to(root):
                report(f"link escapes site: {href}")
                continue
            if not target.is_file():
                report(f"broken internal link: {href}")
            elif link.fragment and target in pages and unquote(link.fragment) not in pages[target].ids:
                report(f"missing anchor: {href}")
    return {"pages": len(pages), "issues": results}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    args = parser.parse_args()
    try:
        result = audit(args.directory)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 1 if result["issues"] or not result["pages"] else 0

if __name__ == "__main__":
    raise SystemExit(main())
