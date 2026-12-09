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
  @page { size: A4; margin: 2cm; }
  body { font-family: "DejaVu Sans", Arial, sans-serif; font-size: 11pt; line-height: 1.5; color: #1a1a1a; }
  h1 { font-size: 20pt; border-bottom: 2px solid #333; padding-bottom: 6px; }
  h2 { font-size: 15pt; margin-top: 28px; border-bottom: 1px solid #999; padding-bottom: 3px; }
  h3 { font-size: 12.5pt; margin-top: 20px; }
  table { border-collapse: collapse; width: 100%; margin: 12px 0; font-size: 9.5pt; }
  th, td { border: 1px solid #999; padding: 4px 8px; text-align: left; }
  th { background: #eee; }
  code { background: #f2f2f2; padding: 1px 4px; border-radius: 3px; font-size: 9.5pt; }
  pre { background: #f2f2f2; padding: 8px; border-radius: 4px; overflow-x: auto; font-size: 8.5pt; white-space: pre-wrap; word-break: break-all; }
  img { max-width: 100%; display: block; margin: 10px auto; }
  blockquote { border-left: 3px solid #ccc; padding-left: 10px; color: #444; }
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
