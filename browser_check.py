"""Smoke-test the packaged HTML in a browser. Run after installing Playwright Chromium."""
import csv
import os

from playwright.sync_api import sync_playwright

from investigate import ROOT


def inspect(browser):
    page = browser.new_page(viewport={"width":1280,"height":900})
    errors = []
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.goto((ROOT / "output/dashboard.html").as_uri())
    assert "41,98,420" in page.locator("#cards").inner_text()
    page.select_option("#channel",label="Paid search")
    page.click("button[value='nrr']")
    assert "97.02%" in page.locator("#cards").inner_text()
    page.click("button[value='retention']")
    assert "59.35%" in page.locator("#tenureStory").inner_text()
    assert "1,224" in page.locator("#designText").inner_text()
    page.select_option("#period",value="2024-01-01")
    assert page.locator("#design").is_hidden()
    assert page.locator("#export").is_disabled()
    page.click("button[value='economics']")
    assert "Twelve billing cycles" in page.locator("#outlook").inner_text()
    page.select_option("#period",value="2026-10-01")
    assert "3.56×" in page.locator("#outlook").inner_text()
    page.fill("#cac1","0")
    assert "3.56×" not in page.locator("#outlook").inner_text()
    page.fill("#margin","-1")
    assert page.locator("#export").is_disabled()
    page.click("#reset")
    with page.expect_download() as info:
        page.click("#export")
    assert "scenario-inr" in info.value.suggested_filename
    with info.value.path().open(encoding="utf-8", newline="") as stream:
        scenario, = csv.DictReader(stream)
    assert scenario["channel"] == "Paid search"
    assert scenario["cutoff"] == "2026-10-01"
    assert float(scenario["assumed_cac_inr"]) == 4500
    assert float(scenario["margin"]) == .70
    page.select_option("#period",value="2026-09-01")
    page.click("button[value='risk']")
    assert page.locator("#period").is_disabled()
    assert "1.93" in page.locator("#testStory").inner_text()
    page.select_option("#population",value="Behaviour")
    assert "4.66" in page.locator("#testStory").inner_text()
    assert page.locator("#examples tbody tr").count()==20
    page.click("button[value='retention']")
    assert page.locator("#period").input_value()=="2026-09-01"
    for width in (1360, 390, 320):
        page.set_viewport_size({"width":width,"height":820})
        for view in ("overview","retention","economics","risk"):
            page.click(f"button[value='{view}']")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (view,width)
            body = page.locator("#"+view).inner_text()
            assert all(word not in body for word in ("undefined","NaN","Infinity"))
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as api:
        with api.chromium.launch(executable_path=os.environ.get("CHROME_BIN")) as browser:
            inspect(browser)
    print("Chromium checks passed.")
