# Headless check for liquid-lab.html (Playwright, software GL). Layout: this repo plus a scratch folder with `npm i three@0.147.0`.
# Adjust the two paths below. Args: JS strings to evaluate, `n:120` runs 120 simulation steps, `shot:name` saves shots/name.png.
# Q=1..5 in the environment sets quality (default 2; one step takes about 0.1 s in software).
import sys, time, subprocess, re
from playwright.sync_api import sync_playwright
src=open('/home/claude/amit2279/soundscape/liquid-lab.html').read()
src=src.replace('https://cdn.jsdelivr.net/npm/three@0.147.0/','node_modules/three/')
open('/home/claude/lt/lab.html','w').write(src)
import os; Q=os.environ.get('Q','2')
srv=subprocess.Popen([sys.executable,'-m','http.server','8772','--bind','127.0.0.1'],cwd='/home/claude/lt',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
time.sleep(1); logs=[]
try:
    with sync_playwright() as p:
        b=p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        pg=b.new_page(viewport={'width':1120,'height':630})
        pg.on('console',lambda m: logs.append(m.type+': '+m.text) if m.type in('error','warning') else None)
        pg.on('pageerror',lambda e: logs.append('PAGEERROR: '+str(e)))
        pg.goto('http://127.0.0.1:8772/lab.html?hold&q='+Q); time.sleep(2)
        for s in sys.argv[1:]:
            if s.startswith('shot:'): time.sleep(.8); pg.screenshot(timeout=120000,path='shots/'+s[5:]+'.png')
            elif s.startswith('n:'):
                for k in range(int(s[2:])//10): pg.evaluate("(()=>{__lab.steps(10); const g=document.querySelector('canvas').getContext('webgl2'); const px=new Uint8Array(4); g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,px);})()")
            else: print('eval:',pg.evaluate(s))
        b.close()
    from PIL import Image
    names=[s[5:] for s in sys.argv[1:] if s.startswith('shot:')]
    ims=[Image.open('shots/'+n+'.png') for n in names]
    sh=Image.new('RGB',(1120*len(ims),630))
    for i,im in enumerate(ims): sh.paste(im,(1120*i,0))
    if ims: sh.save('shots/sheet.jpg',quality=88)
finally:
    srv.terminate()
    print('\n'.join(l for l in logs if 'GPU stall' not in l and 'GL_INVALID' not in l)[:2500] or 'no console output')
