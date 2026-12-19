from pathlib import Path
import tempfile, subprocess, shutil, sys, re, json
from urllib.parse import urlparse
import html as markup
base=Path("additional")
actual=(base/"Android-26.html").read_text(encoding="utf-8")
script=r"""
<script>
try{
 function check(x,n){if(!x)throw new Error(n)}
 check(document.querySelectorAll('figure').length===52,'images');
 check(document.querySelectorAll('article[id]').length===26,'pairs');
 check(document.querySelectorAll('article li.ok').length===26,'correct');
 check(document.documentElement.scrollWidth<=document.documentElement.clientWidth+1,'overflow');
 for(const a of document.querySelectorAll('a[href^="#"]'))check(document.getElementById(a.hash.slice(1)),'anchor '+a.hash);
 window.parent.postMessage('PASS QA 26 pairs '+window.innerWidth,'*')
}catch(e){window.parent.postMessage('FAIL QA '+e.stack,'*')}
</script>"""
program=shutil.which("google-chrome") or shutil.which("chromium")
assert program
for profile in [320,390,1360]:
 with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
  inp=Path(td)/'checks.html'
  (Path(td)/'child.html').write_text(actual.replace('</body>',script+'</body>'),encoding="utf-8")
  inp.write_text('<!doctype html><meta charset="utf-8"><body><script>window.onmessage=e=>document.body.textContent=e.data</script><iframe style="border:0;width:'+str(profile)+'px;height:860px" src="child.html"></iframe></body>',encoding='utf-8')
  cmd=[program,'--headless','--disable-background-networking','--disable-component-update','--no-default-browser-check','--no-first-run','--disable-dev-shm-usage','--disable-gpu','--virtual-time-budget=5000','--user-data-dir='+td+'/profile','--window-size='+str(profile)+',900','--dump-dom',inp.as_uri()]
  if profile==390:cmd.insert(1,'--force-dark-mode')
  res=subprocess.run(cmd,capture_output=True,timeout=70)
  result=res.stdout.decode('utf-8','replace')
  s=re.search('<body[^>]*>(.*?)</body>',result,re.S)
  value=markup.unescape(s.group(1).strip()[:460] if s else '')
  print("BROWSER",profile,value)
  assert res.returncode==0 and value=="PASS QA 26 pairs "+str(profile), (res.stderr[-360:],value)
