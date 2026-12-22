"""Optional Playwright test; use a fresh disposable database."""
import os,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
base=sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:3000"
out=Path(sys.argv[2] if len(sys.argv)>2 else "browser-output");out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
    options={"headless":True,"args":["--no-sandbox","--disable-dev-shm-usage"]}
    if os.getenv("CHROMIUM_PATH"):options["executable_path"]=os.environ["CHROMIUM_PATH"]
    browser=p.chromium.launch(**options);page=browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(base,wait_until="networkidle")
    page.on("dialog",lambda d:d.accept())
    page.get_by_role("button",name="Tasks",exact=True).click()
    page.get_by_role("button",name="Load example tasks").first.click()
    page.get_by_text("Four example tasks loaded.").wait_for()
    page.get_by_role("button",name="AI Forecast",exact=True).click()
    page.get_by_role("heading",name="Day-ahead forecast evaluation").wait_for()
    page.get_by_role("combobox",name="Archived forecast day").select_option("2026-12-01")
    page.get_by_role("combobox",name="Forecast method").select_option("weekly_naive")
    page.get_by_role("combobox",name="Forecast method").select_option("ml")
    page.screenshot(path=str(out/"ai-forecast.png"),full_page=True)
    page.get_by_role("button",name="Use forecast in scheduler").click()
    page.get_by_text("Archived forecast replay · not live").wait_for()
    page.get_by_role("button",name="Run comparison").click()
    page.get_by_role("heading",name="Algorithm comparison").wait_for()
    assert page.get_by_role("combobox",name="Carbon data day").input_value().startswith("GB|archived_ml_forecast|")
    page.screenshot(path=str(out/"ai-scheduler.png"),full_page=True)
    page.get_by_role("button",name="AI Forecast",exact=True).click()
    page.set_viewport_size({"width":390,"height":844})
    page.get_by_role("heading",name="Day-ahead forecast evaluation").wait_for()
    page.screenshot(path=str(out/"ai-mobile.png"),full_page=True)
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
    assert not errors,errors
    browser.close()
    print("PASS: archived forecast page, day/method selection, scheduler integration, mobile width and no JS errors.")
