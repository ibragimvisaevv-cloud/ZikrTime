"""Audit only. Never replace the reviewed assets with unreviewed downloads."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json, csv, hashlib, sys, time, io, re, base64, zlib
import xml.etree.ElementTree as ET
import urllib.request

base = Path('app/src/main/assets/quran')
out = Path('quran-evidence')
out.mkdir(exist_ok=True)
sha = lambda b: hashlib.sha256(b).hexdigest()
manifest = json.loads((base/'manifest.json').read_bytes())
index = manifest['surahs']
assert len(index)==114 and [i['id'] for i in index]==list(range(1,115))
keys = [(i['id'],n) for i in index for n in range(1,i['ayahCount']+1)]
assert len(keys)==6236
ar = 'sources/quran-uthmani.txt'
xml = 'sources/quran-data.xml'
targets = [(ar,'https://tanzil.net/pub/download/index.php?quranType=uthmani&outType=txt-2&agree=true'),
           (xml,'https://tanzil.net/res/text/metadata/quran-data.xml')]
targets += [(f'sources/russian_rwwad/{i}.json',f'https://quranenc.com/api/v1/translation/sura/russian_rwwad/{i}') for i in range(1,115)]
def parsed(path, content):
    if path == ar:
        rows = [s.split('|',2) for s in content.decode('utf-8-sig').splitlines() if s and not s.startswith('#')]
        assert [(int(s),int(a)) for s,a,t in rows]==keys and all(t.strip() for s,a,t in rows)
        return [(s,a,t) for s,a,t in rows]
    if path == xml:
        rows = [n.attrib for n in ET.fromstring(content).findall('./suras/sura')]
        assert [int(r['index']) for r in rows]==list(range(1,115))
        assert [(int(r['ayas']),r['name'],r['tname']) for r in rows]==[(i['ayahCount'],i['nameArabic'],i['nameLatin']) for i in index]
        return rows
    target = int(Path(path).stem)
    rows = json.loads(content)['result']
    assert [(int(r['sura']),int(r['aya'])) for r in rows]==[k for k in keys if k[0]==target]
    assert all(r['translation'].strip() for r in rows)
    return [(r['sura'],r['aya'],r['translation'],r['footnotes']) for r in rows]

def verify(pair):
    path,url=pair
    content=(base/path).read_bytes()
    left=parsed(path,content)
    stamp=datetime.now(timezone.utc).isoformat(timespec='seconds')
    response=None
    error=None
    status='unavailable'
    for i in range(3):
        try:
            request=urllib.request.Request(url,headers={'User-Agent':'ZikrTime-source-verification/0.8.28'})
            with urllib.request.urlopen(request,timeout=18) as file:
                response=file.read(6000000)
            right=parsed(path,response)
            diff=[str(i+1) for i,(l,r) in enumerate(zip(left,right)) if l!=r]
            status='byte-identical' if response==content else 'field-identical' if not diff else 'different'
            error=' '.join(diff[:100])
            break
        except Exception as e:
            error=type(e).__name__+' '+str(e)[:90]
            if i<2: time.sleep(2**i)
    print(path, status, error or '',flush=True)
    return [stamp,path,url,len(left),sha(content),sha(response) if response else '',status,error]
with ThreadPoolExecutor(max_workers=3) as pool:
    rows=list(pool.map(verify,targets))
buf=io.StringIO()
writer=csv.writer(buf)
writer.writerow(['checked_UTC','bundled_path','original_url','rows','bundled_sha256','remote_sha256','status','detail'])
writer.writerows(rows)
data=buf.getvalue().encode('utf-8-sig')
(out/'source-audit.csv').write_bytes(data)
print('SOURCE_SHA256',sha(data))
encoded=base64.b64encode(zlib.compress(data)).decode()
for i in range(0,len(encoded),1500): print('SOURCE_EXPORT',encoded[i:i+1500])
print('Files',len(rows),'matched',sum(r[-2].endswith('identical') for r in rows))
assert all(r[-2]!='different' for r in rows), 'New edition or data mismatch requires human review.'
