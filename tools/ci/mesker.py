"""Public municipal source. Extract only mosque postal addresses, no personal data."""
import urllib.request,io,re,hashlib
import pypdf
url="https://mesker-yrt.ru/documents/pasport/pasport2024.pdf"
req=urllib.request.Request(url,headers={'User-Agent':'ZikrTime public records review, https://github.com/ibragimvisaevv-cloud/ZikrTime'})
with urllib.request.urlopen(req,timeout=60) as r:
 data=r.read(50_000_001)
 assert len(data)<=50_000_000 and data.startswith(b'%PDF')
 print('URL',url,len(data),hashlib.sha256(data).hexdigest())
doc=pypdf.PdfReader(io.BytesIO(data))
for i in range(7,min(len(doc.pages),16)):
 lines=doc.pages[i].extract_text(extraction_mode='layout').splitlines()
 topics=[l.strip() for l in lines if re.search('мечет|мечеть',l,re.I)]
 if not topics and i not in (9,10): continue
 print('PAGE',i+1,len(lines))
 for line in lines:
  cleaned=' '.join(line.split())
  if not re.search(r'мечет|мечеть|ул\.|ул |улиц|пер\.|АЗС|трасса|трассы|имени|им\.',cleaned,re.I):continue
  if re.search(r'\b(имам|тел|телефон|инн|глава|руководитель)\b|\d{5}|@|\+7|\d-\d\d-\d\d',cleaned,re.I):continue
  print('STREET',cleaned[:90])
