from pathlib import Path
import zipfile,io,os,subprocess as sp,hashlib,time,concurrent.futures as cf,datetime as dt
from openpyxl import load_workbook
def check(args):
    var,root=args
    file=Path(var+'.zip')
    for count in range(3):
        with file.open('wb')as out:r=sp.run(['gh','api','repos/'+os.environ['GITHUB_REPOSITORY']+'/actions/artifacts/'+os.environ[var]+'/zip'],stdout=out)
        if r.returncode==0 and zipfile.is_zipfile(file):break
        time.sleep(2**count)
    with zipfile.ZipFile(file)as z:
        names={v.filename for v in z.infolist() if not v.is_dir()}
        assert not any(n.lower().endswith(('.keystore','.jks','.p12','.pem','.key')) for n in names)
        manifest=z.read('SHA256SUMS.txt')
        assert manifest==(Path(root)/'SHA256SUMS.txt').read_bytes()
        files={s[66:]:s[:64] for s in manifest.decode().splitlines()}
        print("MANIFEST",var,len(names),len(files),list(set(files)-names)[:6])
        assert set(files)|{'SHA256SUMS.txt'}==names
        for n,h in files.items():assert hashlib.sha256(z.read(n)).hexdigest()==h,n
        if var=='START':
            assert [v for v in names if v.endswith('.apk')]==['ZikrTime-0.8.28-59.apk']
            assert files['ZikrTime-0.8.28-59.apk']=='3be320f44c65be0d6c14ff8a3d900366b454d9ba197d6005b2d153e5926c6483'
            book=load_workbook(io.BytesIO(z.read('Registry.xlsx')),read_only=True)
            assert len(book.worksheets)==16 and book['Города 59'].max_row==440 and book['Установка 59'].max_row==6
            book=load_workbook(io.BytesIO(z.read('ZikrTime-58-All-Cities.xlsx')),read_only=True)
            assert book['Все даты'].max_row==107021
        else:assert not any(k.lower().endswith('.apk') for k in names)
    print("VALID ZIP",var,file.stat().st_size,hashlib.sha256(file.read_bytes()).hexdigest())
with cf.ThreadPoolExecutor(2)as pool:list(pool.map(check,[('START','owner59'),('DOSSIER','test')]))
print("DONE",dt.datetime.now(dt.timezone(dt.timedelta(hours=3))).isoformat())
