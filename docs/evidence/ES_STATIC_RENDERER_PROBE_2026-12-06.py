import hashlib, json, io
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image
import report_charts_prefix as renderer
assert hashlib.sha256(Path(renderer.__file__).read_bytes()).hexdigest()=='742d47708ccf98f3d969bb8426b3c5130af55ab4783bc8e07fca6f7007ba164e'
base={'type':'bar','x':'Region','y':'Revenue','aggregation':'median','note':'','data':[{'label':'East','value':240},{'label':'West','value':150}]}
malicious='West & <svg onload=alert(1)>'
alt={**base,'data':[base['data'][0],{'label':malicious,'value':150}]}
checks={}; details={}; requests=[]; errors=[]
def check(name,condition):
 checks[name]=bool(condition)
 assert condition,name
try:
 with sync_playwright() as p:
  with p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,chromium_sandbox=True,timeout=10000) as browser:
   details['browser_version']=browser.version
   context=browser.new_context(viewport={'width':900,'height':500},service_workers='block',offline=True)
   def route(r):
    requests.append(r.request.url); r.abort()
   context.route('**/*',route)
   page=context.new_page();page.on('pageerror',lambda exc:errors.append(str(exc)))
   chart=renderer.html_chart(renderer.visual_spec(base)); details['chart_sha256']=hashlib.sha256(chart.encode()).hexdigest()
   page.set_content('<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'"></head><body>'+chart+'</body></html>',timeout=10000)
   svg=page.locator('figure.verified-chart svg'); check('single_visible_svg',svg.count()==1 and svg.is_visible())
   check('chart_title',svg.locator(':scope > title').text_content()=='Median of Revenue by Region')
   bars=svg.locator('rect').filter(has=page.locator('title')); check('exactly_two_bars',bars.count()==2)
   measured=bars.evaluate_all('(bars)=>bars.map(b=>({title:b.querySelector("title").textContent,x:b.x.baseVal.value,y:b.y.baseVal.value,width:b.width.baseVal.value,height:b.height.baseVal.value,fill:getComputedStyle(b).fill}))'); details['bars']=measured
   by={b['title']:b for b in measured};check('exact_values',set(by)=={'East: 240','West: 150'})
   check('correct_geometry',abs(by['East: 240']['height']-170)<.01 and abs(by['West: 150']['height']-106.25)<.01 and all(abs(v['height']+v['y']-218)<.01 for v in measured))
   png=svg.screenshot(); im=Image.open(io.BytesIO(png)).convert('RGB'); details['screenshot_size']=list(im.size); pixels=[]
   # SVG's default preserveAspectRatio=xMidYMid meet: account for letterboxing.
   scale=min(im.width/620,im.height/268); dx=(im.width-620*scale)/2; dy=(im.height-268*scale)/2
   for b in measured:
    pos=(round(dx+(b['x']+b['width']/2)*scale),round(dy+(b['y']+b['height']/2)*scale));pixels.append(im.getpixel(pos))
   details['bar_center_pixels']=pixels;check('both_bars_visibly_painted',all(px==(8,126,139) for px in pixels));Path('rendered-chart.png').write_bytes(png)
   page.set_content('<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src \'none\'">'+renderer.html_chart(renderer.visual_spec(alt)),timeout=10000)
   check('escaped_label_preserved',malicious+': 150' in page.locator('svg rect title').all_text_contents());check('escaped_label_no_injected_elements',page.locator('svg').count()==1 and page.locator('[onload]').count()==0)
   check('no_observed_page_requests',not requests);check('no_page_errors',not errors)
   context.close()
finally:
 result={'scope':'static_renderer_only_no_http','checks':checks,'passed':sum(checks.values()),'total':len(checks),'details':details,'observed_requests':len(requests),'page_errors':errors}
 Path('static-receipt.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
