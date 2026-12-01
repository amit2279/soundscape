import sys, time, subprocess, os, json, numpy as np
from playwright.sync_api import sync_playwright
src=open('/home/claude/soundscape/blob-canvas.html').read().replace('https://cdn.jsdelivr.net/npm/three@0.147.0/','node_modules/three/')
open('/home/claude/lt/lab.html','w').write(src)
N=int(os.environ.get('N','600')); tag=os.environ.get('TAG','d')
srv=subprocess.Popen([sys.executable,'-m','http.server','8779','--bind','127.0.0.1'],cwd='/home/claude/lt',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
time.sleep(1)
def grab(pg,k):
    out={}
    for n in ['vel','wa','wb','dye','div','src']:
        r=pg.evaluate("__lab.rd('%s')"%n); out[n]=np.array(r['d'],dtype=np.float32).reshape(r['h'],r['w'],4)
    np.savez_compressed('shots/%s%d.npz'%(tag,k),**out); pg.screenshot(path='shots/%s%d.png'%(tag,k),timeout=120000)
try:
    with sync_playwright() as p:
        b=p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        pg=b.new_page(viewport={'width':1120,'height':630}); pg.on('pageerror',lambda e: print('ERR',e))
        pg.goto('http://127.0.0.1:8779/lab.html?hold&q=1'); time.sleep(2)
        pg.evaluate("(()=>{const e=document.querySelector('#siz'); e.value=90; e.oninput({target:e}); const D=__lab.info().DA; __lab.burst(D*.35,.5,1.5,0); __lab.burst(D*.65,.5,1.5,4); document.querySelector('#bar').style.display='none';})()")
        def run(n):
            for k in range(n//20): pg.evaluate("(()=>{__lab.steps(20); const g=document.querySelector('canvas').getContext('webgl2'); const px=new Uint8Array(4); g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,px);})()")
        run(40)
        pg.evaluate("(()=>{const D=__lab.info().DA; __lab.stroke(D*.2,.45,D*.8,.55,10); __lab.stroke(D*.8,.4,D*.25,.65,10); __lab.stroke(D*.5,.2,D*.55,.85,10); __lab.stroke(D*.6,.8,D*.3,.3,10);})()")
        run(40); time.sleep(.5); grab(pg,0)
        run(700); grab(pg,1); run(400); grab(pg,2); run(400); time.sleep(.5); grab(pg,3)
        b.close()
finally: srv.terminate()
for k in (0,1,2,3):
    z=np.load('shots/%s%d.npz'%(tag,k)); v=z['vel'][...,:2]; sp=np.hypot(v[...,0],v[...,1]); cov=z['wa'].sum(-1)+z['wb'].sum(-1); h=z['dye'][...,3]
    print(k,'speed max %.4f mean %.5f'%(sp.max(),sp.mean()),'| cover area(>.5) %d  sum %.0f  max %.2f'%((cov>.5).sum(),cov.sum(),cov.max()),'| thick sum %.0f max %.2f'%(h.sum(),h.max()),'| src max %.2f div max %.2f min %.2f'%(z['src'][...,0].max(),z['div'][...,0].max(),z['div'][...,0].min()))
    # grid-scale content of velocity: difference between neighbours vs smooth part
    dx=np.abs(np.diff(v[...,0],axis=1)); print('   |du/dx| per cell: max %.4f  p99 %.4f ; texels per step at max speed (dye) %.3f'%(dx.max(),np.percentile(dx,99),sp.max()/90*z['dye'].shape[0]))
