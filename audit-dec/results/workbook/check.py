#!/usr/bin/env python3
"""Check all nine views and compare exported rows in an ephemeral local browser."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,re,shutil,subprocess,sys
report=Path(sys.argv[1]).read_text(encoding='utf-8')
chrome=shutil.which('google-chrome') or shutil.which('chromium') or shutil.which('chrome')
assert chrome,'Cannot verify the rendered report without Chrome'
js=r"""
<script>
try{
 const expect=(b,s)=>{if(!b)throw Error(s)};
 expect(!window.qaError,window.qaError);expect(views.length===9,'view count');
 for(let i=0;i<9;i++){
   openView(i);
   expect(visible.length===views[i].rows.length,'count '+i);
   expect($('head').querySelectorAll('th').length===views[i].headers.length,'columns '+i);
   expect(document.documentElement.scrollWidth<=window.innerWidth+2,'horizontal page overflow '+i);
   expect(csv().includes(views[i].headers[0]),'CSV header '+i);
   if(i&&visible.length){
     detail(visible[0]);
     expect($('detail').open&&$('more').innerText.length>10,'dialog '+i);
     $('detail').close();
     if(visible.length>40){$('next').click();expect(state.page===1,'page '+i);$('prev').click()}
     $('head').querySelector('button').click();
     expect(state.sort===0,'sort '+i)
   }
 }
 openView(1,'grozny');
 expect(visible.length===1,'Grozny count');
 expect(csv().includes('06:03 07:23 12:30 14:23 16:26 17:55'),'csv schedule');
 detail(visible[0]);
 expect($('more').querySelectorAll('tbody tr').length===6,'six events');
 $('detail').close();
 openView(2,'moscow');expect(visible.length>=2,'Moscow dates');
 $('tools select').selectedIndex=1;$('tools select').dispatchEvent(new Event('change'));
 expect(visible.length===1,'date filter');
 openView(0);expect($('lead').innerText.includes('Грозный'),'overview');
 document.body.innerHTML='<p id="qa">PASSED '+window.innerWidth+'</p>';
}catch(e){document.body.replaceChildren();document.body.textContent='FAIL '+e.message+' '+e.stack}
</script>
""".replace("$('tools select')","document.querySelector('#tools select')")
with TemporaryDirectory() as d:
    sample=Path(d)/'check.html'
    sample.write_text(report.replace('<script>', '<script>window.addEventListener("error",e=>{window.qaError=e.message+" "+e.lineno})</script><script>').replace('</body>',js+'</body>'),encoding='utf-8')
    for aspect in ('1440,920','390,844'):
        cp=subprocess.run([chrome,'--headless=new','--disable-gpu','--disable-background-networking','--disable-sync','--no-default-browser-check','--no-first-run','--disable-dev-shm-usage','--user-data-dir='+d+'/profile','--window-size='+aspect,'--dump-dom',sample.as_uri()],capture_output=True,timeout=60)
        out=cp.stdout.decode('utf-8','replace')
        if not re.search(r'<p id="qa">PASSED \d+</p>',out):
            print('Chrome status',cp.returncode,'stderr',cp.stderr.decode('utf-8','replace')[-1000:]);print('Result',out[-1200:])
            sys.exit(1)
        print(aspect,'verified',re.search(r'PASSED \d+',out)[0])
