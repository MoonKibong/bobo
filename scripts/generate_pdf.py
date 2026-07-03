#!/usr/bin/env python3
"""Generate Korean PDF from markdown using pandoc→HTML + weasyprint.

HTML-based rendering handles CJK tables far better than LaTeX.
"""

import subprocess
import sys
from pathlib import Path

SRC = Path("docs/proposals/MSSQL_MYSQL_TO_EDB_제안서.md")
OUT = Path("docs/proposals/MSSQL_MYSQL_TO_EDB_제안서.pdf")
HTML_TMP = Path("/tmp/ko_report.html")

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;700&family=Noto+Sans+Mono&display=swap');

@page {
    size: A4;
    margin: 2cm 1.8cm;
    @top-left { content: "MSSQL+MySQL→EDB 마이그레이션 제안서"; font-size: 8pt; color: #666; }
    @top-right { content: counter(page) " / " counter(pages); font-size: 8pt; color: #666; }
    @bottom-center { content: "Confidential"; font-size: 8pt; color: #999; }
}

body {
    font-family: 'Noto Sans KR', 'NanumGothic', sans-serif;
    font-size: 9.5pt;
    line-height: 1.5;
    color: #222;
}

h1 { font-size: 20pt; color: #1a235b; margin-top: 1.5em; page-break-before: avoid; }
h2 { font-size: 15pt; color: #1a235b; border-bottom: 2px solid #275dad; padding-bottom: 4px; margin-top: 1.2em; }
h3 { font-size: 12pt; color: #275dad; margin-top: 1em; }
h4 { font-size: 10.5pt; color: #333; margin-top: 0.8em; }

table {
    width: 100%;
    border-collapse: collapse;
    font-size: 8pt;
    margin: 0.8em 0;
    table-layout: auto;
    word-wrap: break-word;
    overflow-wrap: break-word;
}

thead th {
    background-color: #1a235b;
    color: white;
    font-weight: 700;
    padding: 5px 6px;
    text-align: left;
    font-size: 8pt;
    white-space: normal;
}

tbody td {
    padding: 4px 6px;
    border-bottom: 1px solid #ddd;
    vertical-align: top;
    white-space: normal;
    word-break: keep-all;
    overflow-wrap: break-word;
}

tbody tr:nth-child(even) { background-color: #f5f5f5; }
tbody tr:hover { background-color: #e8f0fe; }

/* Prevent tables from breaking across pages badly */
thead { display: table-header-group; }
tr { page-break-inside: avoid; }

/* Make very wide tables scroll-friendly in HTML but fit in PDF */
table td:last-child, table th:last-child {
    max-width: 40%;
}

code {
    font-family: 'Noto Sans Mono', 'Menlo', monospace;
    font-size: 8pt;
    background: #f0f0f0;
    padding: 1px 3px;
    border-radius: 2px;
}

pre {
    background: #f8f8f8;
    border: 1px solid #e0e0e0;
    border-radius: 4px;
    padding: 8px 10px;
    font-size: 7.5pt;
    line-height: 1.4;
    overflow-x: auto;
    white-space: pre-wrap;
    word-wrap: break-word;
    page-break-inside: avoid;
}

pre code {
    background: none;
    padding: 0;
    font-size: inherit;
}

blockquote {
    border-left: 3px solid #275dad;
    margin-left: 0;
    padding-left: 1em;
    color: #555;
    font-style: italic;
}

strong { color: #1a235b; }

hr {
    border: none;
    border-top: 1px solid #ccc;
    margin: 1.5em 0;
}

/* Title page styling */
h1:first-of-type {
    font-size: 24pt;
    text-align: center;
    margin-top: 3em;
    margin-bottom: 0.5em;
}
"""

def main():
    # Step 1: Convert markdown to HTML via pandoc
    print("Converting markdown → HTML...")
    result = subprocess.run(
        [
            "pandoc", str(SRC),
            "-o", str(HTML_TMP),
            "--standalone",
            "--toc", "--toc-depth=3",
            "--columns=200",  # wide columns so pandoc doesn't pre-wrap table cells
            "-V", f"title=MSSQL + MySQL → PostgreSQL EDB 마이그레이션",
            "-V", f"subtitle=타당성 분석 및 프로젝트 계획",
            "-V", f"date=2026-06-24",
            "--highlight-style=pygments",
        ],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"pandoc error: {result.stderr}")
        sys.exit(1)

    # Step 2: Inject custom CSS into the HTML
    print("Injecting CSS...")
    html = HTML_TMP.read_text()
    css_tag = f"<style>{CSS}</style>"
    html = html.replace("</head>", f"{css_tag}\n</head>")
    HTML_TMP.write_text(html)

    # Step 3: Convert HTML to PDF via weasyprint
    print("Converting HTML → PDF via weasyprint...")
    from weasyprint import HTML as WeasyHTML
    WeasyHTML(filename=str(HTML_TMP)).write_pdf(str(OUT))

    size_kb = OUT.stat().st_size / 1024
    print(f"Generated: {OUT} ({size_kb:.0f} KB)")


if __name__ == "__main__":
    main()
