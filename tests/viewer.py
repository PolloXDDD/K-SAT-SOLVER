"""Optional headless UI regression. Requires Python Playwright and Chromium."""

import argparse
import csv
import shutil
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from explorer import build
from records import read_csv


def check(page, html, rows, width):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_viewport_size({"width": width, "height": 1000})
    page.set_content(html)
    page.wait_for_selector("#leaders tr")
    assert len(rows) == page.locator("#leaders tr").count()
    for i, row in enumerate(rows):
        visible = page.locator("#leaders tr").nth(i).locator("td").all_text_contents()
        assert abs(float(visible[1]) - float(row["par2_mean_s"])) <= 0.000051
        assert int(visible[2].replace(",", "").split("/")[0]) == int(row["solved"])
        assert visible[5] == f"{float(row['median_peak_mib']):.2f}"
        assert visible[6] == f"{float(row['max_peak_mib']):.2f}"
    assert not page.evaluate("document.body.scrollWidth > innerWidth")
    first = page.locator("#legend button").first
    first.click()
    assert first.get_attribute("aria-pressed") == "true"
    page.locator("#family").select_option("php")
    page.locator("#answer").select_option("UNSAT")
    page.locator("#round").select_option("1")
    page.locator("#budget").evaluate('(e)=>{e.value="70"; e.dispatchEvent(new Event("input"));}')
    assert "Rescored" in page.locator("#scenario").inner_text()
    page.locator("#cases button").first.click()
    assert page.locator("#detailRows tr").count() == len(rows)
    page.locator("#close").click()
    name = page.locator("#cases button").first.inner_text()
    page.locator("#search").fill(name)
    assert page.locator("#cases button").count() >= 1
    page.locator("#reset").click()
    assert first.get_attribute("aria-pressed") == "false"
    assert page.locator("#search").input_value() == ""
    page.locator("#next").click()
    assert page.locator("#pageLabel").inner_text().startswith("13")
    page.locator("#prev").click()
    page.locator("#caseColumns button").nth(2).click()
    assert page.locator("#caseColumns th").nth(2).get_attribute("aria-sort") == "descending"
    with page.expect_download() as pending:
        page.locator("#download").click()
    with pending.value.path().open() as source:
        saved = list(csv.DictReader(source))
    assert len(saved) == sum(int(row["trials"]) for row in rows)
    assert not errors, errors
    print(f"PASS: {width}px view, scores, filters, chart, drill-down and {len(saved)} CSV rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="development, followup or evaluation bundle")
    args = parser.parse_args()
    overall = [r for r in read_csv(args.bundle / "summary.csv") if r["scope"] == "all"]
    Path("build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir="build") as tmp, sync_playwright() as driver:
        report = Path(tmp) / "viewer.html"
        build(args.bundle, report)
        browser = driver.chromium.launch(executable_path=shutil.which("chromium"), headless=True)
        for size in (1320, 390):
            tab = browser.new_page()
            check(tab, report.read_text(), overall, size)
            tab.close()
        browser.close()
