from pathlib import Path
import hashlib,shutil,csv,html,os,sys,subprocess as sp,time,concurrent.futures as cf
from playwright.sync_api import sync_playwright
d=Path('test')
q=Path('owner59')
q.mkdir(exist_ok=True)
def pull(arg):
    num,name,dest=arg
    for attempt in range(3):
        t=sp.run(['gh','run','download',str(num),'-n',name,'-D',dest])
        if not t.returncode:return
        time.sleep(2**attempt)
    raise RuntimeError(name)
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.worksheet.table import Table, TableStyleInfo
import json,zipfile,datetime as dt,collections
import xml.etree.ElementTree as ET
def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
repo='https://github.com/'+os.environ['GITHUB_REPOSITORY']
jobs=[l.split() for l in Path('package/inputs.txt').read_text().splitlines() if l.strip()][:3]
with cf.ThreadPoolExecutor(4)as pool:list(pool.map(pull,jobs))
check='SHA256SUMS.txt'
for fol in [q,Path('install')]:
    sp.run(['sha256sum','-c','--quiet',check],cwd=fol,check=True)
old=q/'ZikrTime-0.8.28-58.apk'
new=Path('install/ZikrTime-0.8.28-59.apk')
oldhash=hash_file(old)
digest=hash_file(new)
assert oldhash=='fc1c65dec3d69679f89a8a351f3c7ce95bb09407bda861cd1e9c1adcb9b69bc5'
assert digest=='3be320f44c65be0d6c14ff8a3d900366b454d9ba197d6005b2d153e5926c6483'
print('PACKAGES',oldhash,digest)
def assets(apk):
    with zipfile.ZipFile(apk)as z:
        assert z.testzip() is None
        return {p:hashlib.sha256(z.read(p)).hexdigest()for p in z.namelist() if p.startswith('assets/')}
a,b=assets(old),assets(new)
print('DIFFERENCE',len(a),len(b),[(k,a.get(k),b.get(k))for k in sorted(a.keys()|b.keys()) if a.get(k)!=b.get(k)][:18])
print("IDENTICAL ASSETS",len(a))
old.unlink()
(q/check).unlink()
shutil.copy(new,q)
shutil.rmtree(q/'screens')
(q/'screens').mkdir()
def read(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def summaryfile(fname,names,rows):
    with (q/'records'/fname).open('w',encoding='utf-8-sig',newline='')as stream:
        w=csv.writer(stream)
        w.writerow(names)
        for row in rows:
            assert len(names)==len(row),(fname,row)
            w.writerow(row)
summaryfile('assets-58-59.csv',['Файл','SHA-256 файла в APK 58','SHA-256 файла в APK 59'],[[k,a[k],b[k]]for k in sorted(a)])
print('PROOF',list(p.name for p in (d/'proof').glob('**/*.txt')))
root=Path("candidate/app/src/main/res")
langs={}
for locale in ['','-ru','-uz','-tg','-kk','-ky','-az','-tr']:
    v=root/('values'+locale)/'strings.xml'
    groups=ET.parse(v).getroot().findall("string")
    names={x.get('name'):''.join(x.itertext()).strip() for x in groups}
    assert len(names)==len(groups)
    print('LOCALE',locale,len(names),names.get('alarm_service_restricted'))
    langs[locale]=names
for l,v in langs.items():
    assert set(v)==set(langs[''])
    assert all(v.values())
print('SCOPE',len(langs),len(langs['']))
wb=load_workbook(q/'Registry.xlsx')
print('BEFORE',len(wb.worksheets))
wb.save('register-roundtrip.xlsx')
assert len(load_workbook('register-roundtrip.xlsx',read_only=True).worksheets)==12
