import sys, time, subprocess, os
from playwright.sync_api import sync_playwright
Q=os.environ.get('Q','0'); VW=int(os.environ.get('VW','640')); VH=int(os.environ.get('VH','400'))
src=open('/home/claude/amit2279/soundscape/ink-lab.html').read().replace('https://cdn.jsdelivr.net/npm/three@0.147.0/','node_modules/three/')
open('/home/claude/lt/ink.html','w').write(src)
srv=subprocess.Popen([sys.executable,'-m','http.server','8774','--bind','127.0.0.1'],cwd='/home/claude/lt',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
time.sleep(1); logs=[]
FIN="const g=document.querySelector('canvas').getContext('webgl2'); const px=new Uint8Array(4); g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,px);"
try:
    with sync_playwright() as p:
        b=p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        pg=b.new_page(viewport={'width':VW,'height':VH})
        pg.on('console',lambda m: logs.append(m.type+': '+m.text[:400]) if m.type in('error','warning') else None)
        pg.on('pageerror',lambda e: logs.append('PAGEERROR: '+str(e)))
        pg.goto('http://127.0.0.1:8774/ink.html?hold&q='+Q); time.sleep(2); names=[]
        for s in sys.argv[1:]:
            if s.startswith('shot:'):
                t=time.time(); pg.evaluate("(()=>{__lab.draw(); "+FIN+"})()"); time.sleep(.3); pg.screenshot(timeout=180000,path='shots/'+s[5:]+'.png'); names.append(s[5:]); print('draw+shot %.1fs'%(time.time()-t))
            elif s.startswith('n:'):
                t=time.time()
                for k in range(int(s[2:])//5): pg.evaluate("(()=>{__lab.steps(5); "+FIN+"})()")
                print('%s steps %.1fs'%(s[2:],time.time()-t))
            else: print('eval:',pg.evaluate(s))
        b.close()
    from PIL import Image
    ims=[Image.open('shots/'+n+'.png') for n in names]
    if ims:
        sh=Image.new('RGB',(VW*len(ims),VH))
        for i,im in enumerate(ims): sh.paste(im,(VW*i,0))
        sh.save('shots/sheet.jpg',quality=88)
finally:
    srv.terminate()
    print('\n'.join(sorted(set(l for l in logs if 'GPU stall' not in l and 'GL_INVALID' not in l)))[:3000] or 'no console output')
