from pathlib import Path
import os,json,csv,hashlib,io,time,subprocess as sp,zipfile,concurrent.futures as cf,datetime
from openpyxl import load_workbook
repo=os.environ['GITHUB_REPOSITORY']
checks={
    "Start":("quick",['index.html','ZikrTime-0.8.28-58.apk','Registry.xlsx','ZikrTime-58-All-Cities.xlsx','bank.html']),
    "Audit":("deliver",['index.html','compare.html','images/index.html','limits/index.html','questions/ZikrTime-58-Questions.html','Registry.xlsx'])}
def validate(name):
    root,expected=checks[name]
    loc=Path(root)
    rec=os.environ[name.upper()+'_ID']
    assert rec.isdecimal()
    url='repos/'+repo+'/actions/artifacts/'+rec+'/zip'
    orig=Path(name+'.zip')
    for attempt in range(3):
        with orig.open('wb') as stream:
            reply=sp.run(['gh','api',url],stdout=stream)
        if not reply.returncode and zipfile.is_zipfile(orig):break
        time.sleep(2**attempt)
    with zipfile.ZipFile(orig) as z:
        names={v.filename for v in z.infolist() if not v.is_dir()}
        sums=z.read('SHA256SUMS.txt')
        assert sums==(loc/'SHA256SUMS.txt').read_bytes()
        manifest={s[66:]:s[:64]for s in sums.decode('utf-8').splitlines()}
        print("ZIP",name,len(names),"manifest",len(manifest),"missing",list(set(manifest)-names)[:6],"extra",list(names-set(manifest))[:6])
        assert set(expected)<=names
        assert set(manifest)|{'SHA256SUMS.txt'}==names
        assert not any(n.lower().endswith(('.keystore','.jks','.p12','.pem','.key')) for n in names)
        for k,v in manifest.items():
            assert hashlib.sha256(z.read(k)).hexdigest()==v,k
        wb=load_workbook(io.BytesIO(z.read('Registry.xlsx')),read_only=True)
        for key,count in [('Экраны',33),('Теги',360),('Обработчики',1001),('Изображения',104),('Участники',35),('Тесты',273)]:
            assert wb[key].max_row==count+2
        if name=='Start':
            assert os.environ['AUDIT_ID'] in z.read('index.html').decode('utf-8')
            assert z.read('Registry.xlsx')==Path('deliver/Registry.xlsx').read_bytes()
            assert manifest['ZikrTime-0.8.28-58.apk']=='fc1c65dec3d69679f89a8a351f3c7ce95bb09407bda861cd1e9c1adcb9b69bc5'
            cities=load_workbook(io.BytesIO(z.read('ZikrTime-58-All-Cities.xlsx')),read_only=True)
            print("ALL CITIES",[(w.title,w.max_row)for w in cities.worksheets])
            assert len(cities.worksheets)==7 and cities['Все даты'].max_row==107021 and cities['Все города'].max_row==149
        else:
            assert not any(k.lower().endswith('.apk') for k in names)
        print('VERIFIED ZIP',name,orig.stat().st_size,hashlib.sha256(orig.read_bytes()).hexdigest())
with cf.ThreadPoolExecutor(2) as pool:list(pool.map(validate,checks))
print('POSTFLIGHT',datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).isoformat())
