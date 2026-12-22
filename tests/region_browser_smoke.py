"""Browser regression on explicitly unconfigured Türkiye. No provider data is faked."""
import os,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
base=sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:3000"
out=Path(sys.argv[2] if len(sys.argv)>2 else "browser-output");out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
    options={"headless":True,"args":["--no-sandbox","--disable-dev-shm-usage"]}
    if os.getenv("CHROMIUM_PATH"):options["executable_path"]=os.environ["CHROMIUM_PATH"]
    browser=p.chromium.launch(**options);page=browser.new_page(viewport={"width":1440,"height":1000})
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(base,wait_until="networkidle")
    page.get_by_text("Historical actual estimate · Great Britain").wait_for()
    page.get_by_role("combobox",name="Electricity grid").select_option("TR")
    page.get_by_text("Academic API access is not configured.",exact=False).wait_for()
    assert page.get_by_role("button",name="Fetch forecast").is_disabled()
    assert page.get_by_role("button",name="Load day").is_disabled()
    assert page.get_by_role("button",name="Run comparison").is_disabled()
    assert not page.get_by_role("heading",name="Carbon intensity",exact=True).count()
    page.screenshot(path=str(out/"turkiye-unconfigured.png"),full_page=True)
    page.get_by_role("combobox",name="Electricity grid").select_option("GB")
    page.get_by_text("Historical actual estimate · Great Britain").wait_for()
    page.get_by_role("button",name="AI Forecast",exact=True).click()
    page.get_by_role("heading",name="Day-ahead forecast evaluation").wait_for()
    page.get_by_role("combobox",name="Forecast grid").select_option("TR")
    assert not page.get_by_role("heading",name="Day-ahead forecast evaluation").count()
    page.get_by_role("button",name="Load forecast results").click()
    page.get_by_role("alert").get_by_text("Türkiye ML archive is not available.",exact=False).wait_for()
    page.get_by_role("combobox",name="Forecast grid").select_option("GB")
    page.get_by_role("button",name="Load forecast results").click()
    page.get_by_role("heading",name="Day-ahead forecast evaluation").wait_for()
    page.get_by_role("button",name="Use forecast in scheduler").click()
    page.get_by_text("Archived forecast replay · not live").wait_for()
    page.set_viewport_size({"width":390,"height":844})
    page.get_by_role("combobox",name="Electricity grid").select_option("TR")
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
    page.screenshot(path=str(out/"turkiye-mobile.png"),full_page=True)
    assert not errors,errors
    browser.close()
    print("PASS: region switch, honest missing-key status, no stale GB profile, country-specific archive, GB forecasts, mobile width.")
