"""Render Markdown locally. Links are inert during rendering. Requires pandoc and Chromium."""

from common_a import AD
from pathlib import Path
from playwright.sync_api import sync_playwright
import subprocess, sys


def publish(paper, dest):
    pages = paper.read_text().split("\n# ")
    blocks = []
    for i, part in enumerate(pages):
        block = subprocess.check_output(
            ["pandoc", "-f", "gfm", "-t", "html5"],
            input=((("# " if i else "") + part).encode()),
        ).decode()
        blocks.append(
            "<section><header><span>RCA &nbsp; / &nbsp; APACHE</span><span>Рабочий текст &nbsp; · &nbsp; "
            + str(i + 1)
            + " / "
            + str(len(pages))
            + "</span></header><article>"
            + block
            + "</article></section>"
        )
    html = (
        '<!doctype html><meta charset="UTF-8"><html lang="ru"><title>Когда путь по логам помогает найти исправление</title><style>'
        + (AD / "paper.css").read_text()
        + "</style>"
        + "".join(blocks)
        + "</html>"
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path="/usr/bin/chromium", headless=True, args=["--no-sandbox"]
        )
        page = browser.new_page(viewport=dict(width=794, height=1123))
        page.set_content(html)
        page.emulate_media(media="print")
        metrics = page.evaluate("""() => [...document.querySelectorAll('section')].map(e=>{
          const a=e.querySelector('article');
          let size=16.5;
          e.style.fontSize=size+'px';
          while(a.getBoundingClientRect().bottom-e.getBoundingClientRect().top>1062 && size>12){
             size-=.15;e.style.fontSize=size+'px'
          }
          return [size.toFixed(2), (a.getBoundingClientRect().bottom-e.getBoundingClientRect().top).toFixed(0),e.scrollWidth]
        })""")
        print(metrics)
        assert all(
            float(s) > 12 and int(bottom) <= 1063 and width <= 797
            for s, bottom, width in metrics
        )
        page.pdf(
            path=str(dest),
            print_background=True,
            prefer_css_page_size=True,
            tagged=True,
            outline=True,
        )
        page.locator("section").nth(2).screenshot(path=str(dest.with_suffix(".png")))
        browser.close()


if __name__ == "__main__":
    publish(AD / "PAPER.md", Path(sys.argv[1]))
