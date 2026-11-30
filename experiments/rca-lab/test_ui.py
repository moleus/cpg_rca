"""Exercise the file:// lab with networking disabled in isolated WebKit and Chromium."""
from pathlib import Path
from playwright.sync_api import sync_playwright


def main():
    url=Path("lab.html").resolve().as_uri()
    with sync_playwright() as pw:
        for engine in ("webkit","chromium"):
            browser=getattr(pw,engine).launch()
            for width in (390,1200):
                page=browser.new_page(viewport={"width":width,"height":850})
                errors=[]
                page.on("pageerror",lambda e: errors.append(str(e)))
                remote=[]
                def reject_remote(route):
                    remote.append(route.request.url)
                    route.abort()
                page.route("http://**/*", reject_remote)
                page.route("https://**/*", reject_remote)
                page.goto(url)
                page.context.set_offline(True)
                chart=page.locator("#chart")
                assert "191 / 360" in chart.inner_text()
                page.select_option("#experiment","product")
                assert "45 / 90" in chart.inner_text()
                page.select_option("#rk",".25")
                assert "33 / 90" in chart.inner_text()
                page.select_option("#experiment","multi")
                page.select_option("#rk",".25")
                assert "251 / 360" in chart.inner_text()
                page.select_option("#budget","3")
                assert "351 / 360" in chart.inner_text()
                page.select_option("#shift","60")
                assert "323 / 360" in chart.inner_text()
                page.select_option("#sys","TT")
                assert "/ 120" in chart.inner_text()
                page.select_option("#release","2.18.0")
                assert "в 0 из 3" in page.locator("#bugResult").inner_text()
                page.select_option("#release","3.10.1")
                page.select_option("#restart","yes")
                assert "в 3 из 3" in page.locator("#bugResult").inner_text()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert not errors,errors
                assert not remote,remote
                page.locator("#rank").scroll_into_view_if_needed()
                page.screenshot(path=f"{engine}-{width}.png")
                print("Verified",engine,width,flush=True)
                page.close()
            browser.close()


if __name__=="__main__":
    main()
