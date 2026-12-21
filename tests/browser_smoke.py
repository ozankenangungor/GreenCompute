"""Optional browser smoke test; requires Playwright. Use a disposable DB."""
import os,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
base=sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:3000'
out=Path(sys.argv[2] if len(sys.argv)>2 else 'browser-output');out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
 opts={'headless':True,'args':['--no-sandbox','--disable-dev-shm-usage']}
 if os.getenv('CHROMIUM_PATH'):opts['executable_path']=os.environ['CHROMIUM_PATH']
 browser=p.chromium.launch(**opts)
 page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(base,wait_until='networkidle')
 page.get_by_role('button',name='Load example tasks').click()
 page.get_by_text('Four example tasks loaded.').wait_for()
 page.get_by_role('button',name='Overview',exact=True).click()
 page.locator('.bars').wait_for()
 page.screenshot(path=str(out/'overview.png'),full_page=True)
 page.get_by_role('button',name='Tasks',exact=True).click()
 page.get_by_placeholder('Database backup').fill('UI smoke task')
 page.get_by_role('button',name='Add task',exact=True).click()
 page.get_by_text('Task saved.').wait_for()
 page.get_by_role('row').filter(has_text='UI smoke task').get_by_role('button',name='Edit').click()
 page.get_by_placeholder('Database backup').fill('Updated smoke task')
 page.get_by_role('button',name='Save changes').click()
 page.get_by_text('Updated smoke task',exact=True).wait_for()
 page.get_by_role('row').filter(has_text='Updated smoke task').get_by_role('button',name='Delete').click()
 page.get_by_text('Updated smoke task',exact=True).wait_for(state='detached')
 page.get_by_role('button',name='Run comparison',exact=False).click()
 page.get_by_role('heading',name='Algorithm comparison').wait_for()
 page.screenshot(path=str(out/'scheduler.png'),full_page=True)
 page.get_by_role('button',name='FIFO',exact=True).click()
 page.get_by_role('button',name='Carbon-aware',exact=True).click()
 page.get_by_role('button',name='Experiments',exact=True).click()
 page.get_by_role('button',name='Run experiments').click()
 page.get_by_role('heading',name='Results by load').wait_for()
 page.screenshot(path=str(out/'experiments.png'),full_page=True)
 page.set_viewport_size({'width':390,'height':844})
 page.get_by_role('button',name='Overview',exact=True).click()
 page.screenshot(path=str(out/'mobile.png'),full_page=True)
 assert not errors,errors
 assert page.evaluate('document.documentElement.scrollWidth === window.innerWidth')
 print('PASS browser: example tasks, add, edit, delete, compare, algorithm switch, experiments, mobile width and no JS errors')
 browser.close()
