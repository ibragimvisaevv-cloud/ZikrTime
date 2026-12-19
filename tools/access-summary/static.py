from pathlib import Path
import re,csv,json,xml.etree.ElementTree as ET,collections as C,sys
D=Path(__file__).parent
repo=D.parents[1]/"integrated"
if not (repo/"app").exists():repo=Path.cwd()
overlay=D.parents[1]/"patches"/"accessibility"
app=repo/"app/src/main"
def save(fn,headers,rows):
 with (D/(fn+'.csv')).open('w',newline='',encoding='utf-8-sig')as f:
  w=csv.writer(f);w.writerow(headers);w.writerows(rows)
def values(folder):
 data={}
 for x in sorted(folder.glob('*.xml')):
  for node in ET.parse(x).getroot().findall("string"):
   if node.get("translatable")=='false':continue
   k=node.get("name")
   if k in data: raise RuntimeError(k)
   data[k]=''.join(node.itertext()).replace("\\'","'").strip()
 return data
res=app/'res'
languages=['ru','en','uz','tg','kk','ky','az','tr']
memo={l:values(res/("values" if l=="en" else 'values-'+l))for l in languages}
def fmt(v):
 return sorted(re.findall(r'(?<!%)%(?:(?:\d+)\$)?(?:[-0+# ]*\d*(?:\.\d+)?)?[a-zA-Z]',v))
comp=[]
for k,v in sorted(memo['en'].items()):
 for lang,r in memo.items():
  b=r.get(k,''); a=fmt(v);z=fmt(b)
  flag="OK" if b and a==z else "пропуск" if not b else "формат"
  comp.append([lang,k,flag,v,b,' '.join(a),' '.join(z)])
save("localized-ui",["locale","resource","check","en","local","required","observed"],comp)
print('resources',len(comp),C.Counter(r[2]for r in comp))
print('missing or format differences',[x[:3]for x in comp if x[2]!="OK"][:26])
def end(t,idx,start,finish):
 count=0
 for i in range(idx,len(t)):
  if t[i]==start:count+=1
  if t[i]==finish:
   count-=1
   if count==0:return i
 return len(t)-1
buttons=[]
for u in sorted((app/'java').rglob("*.kt")):
 local=overlay/u.relative_to(repo)
 txt=(local if local.exists() else u).read_text('utf-8-sig')
 for m in re.finditer(r'\b(?:Filled|Outlined|FilledTonal)?Icon(?:Toggle)?Button\s*\(',txt):
  i=m.start();j=end(txt,m.end()-1,'(',')')
  t=txt.find('{',j)
  if t!=-1 and not txt[j+1:t].strip():j=end(txt,t,'{','}')
  excerpt=re.sub(r'\s+',' ',txt[i:j+1].strip())
  icons=list(re.findall(r'(?:\bIcon\(|\bImage\(|contentDescription\s*=)([^}]{0,255})',excerpt))
  label='есть подпись' if re.search(r'(?:contentDescription\s*=\s*(?!null\b)|,\s*(?:stringResource|clarityCopy|[a-zA-Z]+[Ll]abel|label|title|description)\b)',excerpt) else 'проверить вручную'
  if re.search(r'contentDescription\s*=\s*null\b|(?:Icon|Image)\([^\n]{1,140}?,\s*null\b',excerpt):label='проверить родителя'
  if 'semanticsDescription(' in excerpt:label='подпись через semanticsDescription'
  buttons.append([u.name,txt.count('\n',0,i)+1,label,excerpt[:680]])
save('icon-buttons',['file','line','static_hint','source'],buttons)
print('buttons',len(buttons),C.Counter(v[2]for v in buttons))
for f,l,k,v in buttons:
 if k!='есть подпись':print(f,l,v[:220])
