"""Run against the local playground with Playwright and Chrome installed."""
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(os.getenv("HARSHE_URL","http://127.0.0.1:8765"))
    page.wait_for_selector("#cons button")
    assert page.locator(".keys button").count() == 42
    for width in (375, 768, 1280):
        page.set_viewport_size({"width":width,"height":980})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("#clear")
    for key in ["b","Shift+a","Alt+-","b","a","Alt+/"]:
        page.keyboard.press(key)
    assert page.inner_text("#reading") == "bàabá"
    page.click("#play")
    page.wait_for_function("document.querySelector('audio').currentTime>0")
    with page.expect_download() as download:
        page.click("#save")
    assert download.value.path().read_bytes()[:4] == b"RIFF"
    page.click("text=Compare")
    assert page.is_hidden("#save")
    page.click("#play")
    page.wait_for_function("document.querySelector('audio').currentTime>0")
    page.click("#play")
    assert page.evaluate("document.querySelector('audio').paused")
    assert not errors, errors
    browser.close()
