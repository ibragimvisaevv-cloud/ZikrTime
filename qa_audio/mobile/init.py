"""Runner-only test fixtures. No optical or audio output, no release/signing action."""
from pathlib import Path
import zipfile, urllib.request, json, hashlib, xml.etree.ElementTree as ET
test=Path("app/src/androidTest/assets")
test.mkdir(parents=True,exist_ok=True)
for voice in ["mishary-alafasy", "mahmoud-husary", "yasser-dosari", "muhammad-minshawi"]:
    catalog = Path("app/src/main/assets/quran_audio") / ("alafasy.json" if voice=="mishary-alafasy" else voice+"/catalog.json")
    if catalog.exists(): raw=catalog.read_bytes()
    else:
        with zipfile.ZipFile(f'app/recitation-packs/{voice}-01.zip') as z: raw=z.read(f'quran_audio/{voice}/catalog.json')
    track=next(t for t in json.loads(raw)['tracks'] if t['surah_id']==1)
    url=f"https://cdn.mp3quran.net/audio/{voice}/r1/001.mp3"
    assert track['url']==url
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"ZikrTime/0.8.28"}),timeout=45) as r:
        assert r.status==200 and r.geturl().startswith('https://cdn.mp3quran.net/')
        b=r.read(8*1024*1024)
    sha=hashlib.sha256(b).hexdigest()
    assert len(b)==track['size_bytes'] and sha==track['sha256']
    print('MEDIA',voice,len(b),sha)
    (test/(voice+".mp3")).write_bytes(b)
ET.register_namespace("android","http://schemas.android.com/apk/res/android")
ET.register_namespace("tools","http://schemas.android.com/tools")
path=Path("app/src/main/AndroidManifest.xml")
doc=ET.parse(path); node=doc.getroot()
key="{http://schemas.android.com/apk/res/android}name"
for tag in list(node):
    if tag.attrib.get(key)=="android.permission.INTERNET":node.remove(tag)
node.insert(0,ET.Element('uses-permission',{key:'android.permission.INTERNET','{http://schemas.android.com/tools}node':'remove'}))
doc.write(path,encoding='utf-8')
