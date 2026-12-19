from pathlib import Path
import base64,zlib,gzip,re,json,os,zipfile,hashlib,io,subprocess
from collections import defaultdict
def jobdata(job):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        target=Path(td)/'closed-job.log'
        subprocess.run(['gh','api','repos/'+os.environ['GITHUB_REPOSITORY']+'/actions/jobs/'+str(job)+'/logs','--output',str(target)],check=True)
        payload=target.read_bytes()
    d=defaultdict(list)
    for line in payload.decode('utf-8-sig','replace').splitlines():
        m=re.search(r'Z PUBLIC_CALENDAR_DATA ([\w\.\-]+) ([A-Za-z0-9+/=]+)\s*$',line)
        if m:d[m[1]].append(m[2])
    return {k:gzip.decompress(base64.b64decode(''.join(v),validate=True)) for k,v in d.items() if not k.startswith('preview-') and not k.startswith('www.')}
def digest(b):return hashlib.sha256(b).hexdigest()
raw=Path("raw")
for job in (155925580898,155927522001):
    d=jobdata(job)
    print("DIAG","job",job,"files",sorted(d.keys()))
    assert len(d)>2
    dest=raw/str(job);dest.mkdir(exist_ok=True,parents=True)
    for k,data in d.items():
        assert Path(k).name==k and '..' not in k
        if k not in ('requests.json','times-page-4.txt','positions-page-4.json','dum.json','mosque.json','zori.json') and not re.fullmatch(r'(?:grozny|gudermes)-2026-\d\d\.json',k):continue
        (dest/k).write_bytes(data)
        if k in ('grozny-2026-01.json','times-page-4.txt','positions-page-4.json','dum.json','mosque.json','requests.json'):
            print("DIAG",k,repr(data.decode('utf-8')[:(1250 if 'page-4' in k else 420)]))
    for req in json.loads(d['requests.json']):
        if req.get('key')=='zori-islam-1-2026':
            print("DIAG","PDF",req)
            assert req['sha256']=='be4d601cbbfef07c1eec025f7dfc64963413a8a3063e3c07cbcc1dcf4773a5a1'
        elif req.get('key','')+'.json' in d and re.fullmatch(r'(?:grozny|gudermes)-2026-\d\d',req['key']):
            assert req['sha256']==digest(d[req['key']+'.json'])
root=Path("print/samples/page")
b=base64.b64decode(''.join(p.read_text().strip() for p in sorted(root.glob('part*'))),validate=True)
assert digest(b)==(root/'sha.txt').read_text().split()[0]
with zipfile.ZipFile(io.BytesIO(b)) as z:
    data=z.read('p4.png')
    assert data.startswith(b'\x89PNG')
    (raw/'155927522001/p4.png').write_bytes(data)
    print("DIAG","Grozny table",digest(data),len(data))
