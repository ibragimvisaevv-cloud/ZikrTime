from pathlib import Path
import collections as C, csv,json,sys,hashlib,shutil
from playwright.sync_api import sync_playwright
d=Path("deliver")
with sync_playwright() as pw:
    chrome=pw.chromium.launch(executable_path=shutil.which("google-chrome"),args=['--disable-dev-shm-usage','--no-sandbox'])
    for width in [360,1280]:
        screen=chrome.new_page(viewport={'width':width,'height':930})
        errors=[]
        screen.on("pageerror",lambda e: errors.append(str(e)))
        screen.goto((d/'index.html').resolve().as_uri())
        screen.wait_for_selector('#listing details')
        n=screen.locator('#listing details').count()
        assert n>=130
        screen.locator('#query').fill('Грозный')
        assert 0<screen.locator('#listing details').count()<n
        screen.locator('#clear').click()
        screen.locator('#status').select_option('Открыто')
        assert screen.locator('#listing details').count()>0
        screen.locator('#listing summary').first.click()
        assert screen.locator('#listing details[open]').count()==1
        screen.locator('#clear').click()
        screen.locator('#vtitle').click()
        screen.locator('#wtitle').click()
        assert screen.locator('figure').count()>=10
        missing=screen.evaluate('''() => [...document.querySelectorAll('a[href],img[src]')].map(e=>e.getAttribute('href')||e.getAttribute('src')).filter(x=>x.startsWith('http')===false&&!x.startsWith('#'))''')
        missing=[s for s in missing if not(d/s).is_file()]
        actual=screen.evaluate('document.documentElement.scrollWidth')
        print('BROWSER',width,n,actual,'broken links',missing[:10],errors)
        assert not errors and not missing and actual<=width
        screen.goto((d/'compare.html').resolve().as_uri())
        screen.wait_for_selector('figure img')
        seen=screen.evaluate('''async () => {
          const problems=[];
          for (let k=0;k<data.length;++k)for(let m of ['light','dark']){
              show(k,m);
              for (let el of pics){await el.decode();if(el.naturalWidth!==720||el.naturalHeight!==1600)problems.push([el.src,el.naturalWidth,el.naturalHeight])}
          }
          show(0,'light');
          return [data.length,document.documentElement.scrollWidth,problems]
        }''')
        assert not errors and seen==[33,width,[]]
        screen.close()
    chrome.close()
with (d/'SHA256SUMS.txt').open('w')as stream:
    for f in sorted(d.rglob('*')):
        if f.is_file() and f!=d/'SHA256SUMS.txt':
            stream.write(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.relative_to(d).as_posix()+'\n')
print('TOTAL',len((d/'SHA256SUMS.txt').read_text().splitlines()))
