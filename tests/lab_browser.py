"""Run with .voice/bin/python tests/lab_browser.py. Creates an isolated archive."""
import os
import sys
import subprocess
import tempfile
import zipfile
from contextlib import contextmanager
from playwright.sync_api import sync_playwright

@contextmanager
def isolated():
    with tempfile.TemporaryDirectory() as home:
        server = subprocess.Popen([sys.executable,"tools/playground.py","8799"],
            env=dict(os.environ,HARSHE_HOME=home),stdout=subprocess.PIPE,text=True)
        try:
            assert "8799/lab" in server.stdout.readline()
            yield
        finally:
            server.terminate()
            server.wait()

with isolated(), sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome",args=[
        "--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"])
    page = browser.new_page(viewport={"width":1200,"height":960})
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.on("console",lambda e: print(e.text) if e.type=="error" else None)
    page.goto("http://127.0.0.1:8799/lab")
    page.wait_for_selector("#list button")
    assert page.inner_text("#label")=="sànnú"
    page.fill("#dialect","Test")
    page.click("#speak")
    page.wait_for_function("document.querySelector('#model').currentTime>0")
    page.select_option("#rating","Wrong")
    page.click("#issues input")
    for i in (1,2):
        page.click("#record")
        page.wait_for_function("document.querySelector('#time').textContent.includes('1.0 s')")
        page.click("#record")
        page.wait_for_function(f"document.querySelector('#takes').length=={i}")
    page.wait_for_selector("#metrics")
    page.click("#approve")
    page.wait_for_selector("#revoke")
    page.reload()
    page.wait_for_selector("#revoke")
    assert page.input_value("#rating")=="Wrong"
    assert page.is_checked("#issues input")
    page.click("#coverageBtn")
    page.wait_for_selector("#coverage:not([hidden])")
    assert "Prompts in catalogue" in page.inner_text("#covTotals")
    assert page.locator("#covDialects tr").count() == 2
    assert page.locator("#covTones tr").count() >= 2
    assert page.locator("#covSegments tr").count() > 1
    page.click("#coverageBack")
    page.wait_for_selector("#studio:not([hidden])")
    page.once("dialog", lambda d: d.accept("Sannu da zuwa Birnin Sokoto."))
    page.click("#new")
    page.wait_for_selector("#badge:has-text('Custom')")
    assert page.input_value("#spelling") == "sànnú dà zúwàa bír̃nín sòkòtóo."
    page.click("#quiz")
    page.select_option("#source","Approved recordings")
    page.click("#question")
    page.fill("#answer","sànnú")
    page.click("#check")
    page.wait_for_selector("text=Correct!")
    page.click("#back")
    with page.expect_download() as download:
        page.click("a[download][href='/dataset.zip']")
    with zipfile.ZipFile(download.value.path()) as z:
        assert [n for n in z.namelist() if n.endswith(".wav")]==["wav/2.wav"]
        assert z.read("train.jsonl")
    for width in (375,768,1280):
        page.set_viewport_size({"width":width,"height":950})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),width
    page.fill("#search","baba")
    page.locator("#list button").first.click()
    page.wait_for_selector("text=/bàː.bá/",state="attached")
    page.click('a[href="/"]')
    page.wait_for_selector("#voice option:nth-child(2)",state="attached")
    page.select_option("#voice",index=1)
    page.click("text=Hello")
    page.click("#play")
    page.wait_for_function("document.querySelector('audio').currentTime>0")
    assert page.is_disabled("#speed")
    page.click("#study")
    page.wait_for_selector("#badge:has-text('Custom')")
    assert not errors, errors
    browser.close()
