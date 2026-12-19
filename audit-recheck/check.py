from pathlib import Path
import tempfile, subprocess, shutil, sys, re, json
from urllib.parse import urlparse
import html as markup
base=Path(sys.argv[1] if len(sys.argv)>1 else "deliver")
actual=(base/"ZikrTime-58-Questions.html").read_text(encoding="utf-8")
script=r"""
<script>
try {
 function ok(x,message){if(!x)throw new Error(message)}
 function bounds(label){
   let w=document.documentElement.clientWidth;
   ok(document.documentElement.scrollWidth<=w+1,label+' width '+w+' x '+document.documentElement.scrollWidth);
 }
 ok(!window.qaError,window.qaError)
 ok(found.length===450,'all')
 bounds('bank')
 by('change').value='changed';update();ok(found.length===101,'changed');
 by('change').value='source';update();ok(found.length===49,'source');
 by('change').value='text';update();ok(found.length===52,'text');
 by('change').value='same';update();ok(found.length===349,'same');
 reset();by('level').value='3';update();ok(found.length===150,'difficulty');
 flip(1);ok(current===1,'next');flip(-1);ok(current===0,'previous');
 reset();
 let n=0
 for (const k of Object.keys(data.l)){
    by('lang').value=k;by('lang').dispatchEvent(new Event('change'));
    by('search').value='quran_suras';update();ok(found.length===1,'id '+k);
    openCard(found[0]);ok(by('panel').querySelectorAll('li.good').length===2,'correct '+k);
    ok(by('panel').querySelectorAll('img').length===(full||k==='ru'?3:0),'photos '+k);
    ok(by('panel').querySelector('details'),'diff '+k);
    by('panel').querySelector('details').open=true;
    const d=by('detail');ok(d.scrollWidth<=d.clientWidth+1,'modal '+k);
    d.close();reset();
    switchView('azkar');period('evening');ok(by('azcards').children.length===9,'night '+k);bounds('night '+k);
    period('morning');ok(by('azcards').children.length===9,'day '+k);bounds('day '+k);
    switchView('questions');n++;
 }
 by('lang').value='ru';reset();
 by('search').value='l3x_will_reconciliation';update();
 ok(found.length===1,'language only');openCard(found[0]);ok(by('panel').querySelector('details')===null,'ru without diff');by('detail').close();
 reset();
 let arabic=found.find(e=>e.t.ru.b[1]);
 openCard(arabic);ok(by('panel').querySelector('.ar').dir==='rtl','Arabic direction');by('detail').close();
 let repeats=0
 for (const [k,v] of Object.entries(data.checked)){
   by('lang').value=k;by('lang').dispatchEvent(new Event('change'));
   for (const i of Object.keys(v)){
     const e=data.b.find(d=>d.i===i);openCard(e);
     ok(by('panel').querySelector('.pair').getAttribute('href')==='repeat/Android-26.html#'+k+'-'+i,'pair '+k+' '+i);
     ok(by('panel').querySelector('img').src.endsWith('/repeat/new/'+k+'/'+i+'-prompt.jpg'),'prompt '+k+' '+i);
     ok(by('panel').querySelectorAll('img').length===(full||k==='ru'?3:1),'count '+k+' '+i);
     const d=by('detail');ok(d.scrollWidth<=d.clientWidth+1,'modal '+k+' '+i);d.close();repeats++;
   }
 }
 ok(repeats===26,'26 reviewed');
 switchView('method');ok(by('urls').children.length===8 && by('download').children.length===12,'links');bounds('sources');
 ok(!window.qaError,window.qaError)
 window.parent.postMessage('PASS QA '+n+' languages '+window.innerWidth,'*')
} catch (e){window.parent.postMessage('FAIL QA '+e.stack,'*')}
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
  assert res.returncode==0 and value=="PASS QA 8 languages "+str(profile), (res.stderr[-360:],value)
