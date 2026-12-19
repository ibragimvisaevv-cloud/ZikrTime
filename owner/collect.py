from pathlib import Path
import shutil, subprocess as sp, concurrent.futures as cf, time, hashlib
D=Path('deliver')
def fetch(line):
    n,name,dest=line.split()
    if name=='ZikrTime-58-evidence-current':p=D
    else:p=D/dest
    for attempt in range(3):
        q=sp.run(['gh','run','download',n,'-n',name,'-D',str(p)],text=True,capture_output=True)
        if q.returncode==0:print("OK",name);return
        print("retry",n,name,q.stderr[:190])
        time.sleep(2**attempt)
    raise RuntimeError(name)
fetch('50553074031 ZikrTime-58-evidence-current .')
for n in ('50551763200-ZikrTime-58-Questions','50551119983-ZikrTime-headings-300dp','50549996496-ZikrTime-accessibility-audit'):
    old=D/'proof'/n
    if old.exists():shutil.rmtree(old)
if (D/'forms').exists():(D/'forms').rename(D/'forms-first')
with cf.ThreadPoolExecutor(4)as pool:
    list(pool.map(fetch,Path('owner/artifacts.txt').read_text().strip().splitlines()))
for f in D.rglob('*.apk'):raise AssertionError(f)
for f in D.rglob('*.jks'):raise AssertionError(f)
