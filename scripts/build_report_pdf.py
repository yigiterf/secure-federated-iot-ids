#!/usr/bin/env python3
"""report/rapor.md -> report/rapor.pdf (pandoc/LaTeX kurulu değil; Chrome
headless'in print-to-pdf özelliğini kullanıyoruz, ek bir büyük paket
kurmaya gerek kalmadan)."""
import shutil
import subprocess
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "report"
MD_PATH = REPORT_DIR / "rapor.md"
HTML_PATH = REPORT_DIR / "_rapor_build.html"
PDF_PATH = REPORT_DIR / "rapor.pdf"

CSS = """
<style>
  @page { size: A4; margin: 1.6cm 1.7cm; }
  body { font-family: "DejaVu Sans", Arial, sans-serif; font-size: 10pt; line-height: 1.4; color: #1a1a1a; }
  h1 { font-size: 17pt; margin: 0 0 6px; border-bottom: 2px solid #333; padding-bottom: 4px; }
  h2 { font-size: 12.5pt; margin: 14px 0 5px; border-bottom: 1px solid #999; padding-bottom: 2px; }
  h3 { font-size: 10.5pt; margin: 10px 0 4px; }
  p { margin: 4px 0 6px; }
  ul, ol { margin: 3px 0 6px; padding-left: 20px; }
  table { border-collapse: collapse; width: 100%; margin: 6px 0 8px; font-size: 8.8pt; }
  th, td { border: 1px solid #999; padding: 2px 5px; text-align: left; }
  th { background: #eee; }
  code { background: #f2f2f2; padding: 0 3px; border-radius: 3px; font-size: 8.4pt; }
  pre { background: #f2f2f2; padding: 5px 7px; border-radius: 4px; font-size: 8.2pt; white-space: pre-wrap; word-break: break-all; margin: 5px 0; }
  img { max-width: 100%; max-height: 9.2cm; object-fit: contain; display: block; margin: 6px auto; }
  blockquote { border-left: 3px solid #ccc; padding-left: 10px; color: #444; }
  tr, img, pre { page-break-inside: avoid; }
</style>
"""


def build_html():
    text = MD_PATH.read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    html = f"<!DOCTYPE html><html><head><meta charset='utf-8'>{CSS}</head><body>{body}</body></html>"
    HTML_PATH.write_text(html, encoding="utf-8")


def build_pdf():
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        print("Hata: google-chrome/chromium bulunamadı.", file=sys.stderr)
        sys.exit(1)

    subprocess.run(
        [
            chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
            f"--print-to-pdf={PDF_PATH}",
            "--no-pdf-header-footer",
            f"file://{HTML_PATH}",
        ],
        check=True,
    )


if __name__ == "__main__":
    build_html()
    build_pdf()
    HTML_PATH.unlink(missing_ok=True)
    print(f"Kaydedildi: {PDF_PATH}")
