from pathlib import Path
import re,csv,sys,collections,xml.etree.ElementTree as ET
root=Path(__file__).resolve().parents[1]
phase=sys.argv[1] if len(sys.argv)>1 else 'base'
src=root/phase/'app/src/main'
out=root/'results'/'inventory'/phase
out.mkdir(exist_ok=True,parents=True)
p=src/'java/com/zikrtime/app'
text=lambda f:f.read_text(encoding="utf-8-sig")
def write(name,header,rows):
 with open(out/name,'w',encoding='utf-8-sig',newline='') as h:
  w=csv.writer(h);w.writerow(header);w.writerows(rows)
 print(name,len(rows))
nav=text(p/'ui/Nav.kt')
activity=text(p/'MainActivity.kt')
routes={}
for a in ('Tab','Screen'):
 for key in re.search('enum class '+a+r' \{(.*?)\}',nav)[1].split(','):
  k=a+'.'+key.strip()
  x=re.search(re.escape(k)+r' -> (?:com.zikrtime.app.ui.)?(\w+)\(',activity)
  routes[k]=x[1] if x else 'wrapper'
routes['FirstRun']='OnboardingScreen'
lookup=collections.defaultdict(list); routes['FirstRun']='OnboardingScreen'
for key,target in routes.items():lookup[target].append(key)
locs=collections.defaultdict(list); users=collections.defaultdict(set)
controls=[];paths=collections.defaultdict(set);refs=collections.defaultdict(set)
buttons=re.compile(r'(?<![\w])(?:[A-Z]\w*(?:Button|Field|Dialog|Sheet|Slider)|Button|SwitchRow|RadioLine|DestinationRow|AlertDialog|Switch|Slider|Checkbox|BackHandler|SwipeToDismissBox|onValueChange|onClick|onLongClick|onCheckedChange|onDismissRequest|onTap|onSelect|onChange|onToggle|onBack|onLongPress|onDoubleTap|clickable|toggleable|combinedClickable|selectable|pointerInput|detect\w+Gestures|transformable|draggable|scrollable|verticalScroll|horizontalScroll|ACTION_VIEW|OpenDocument|RequestPermission|testTag)\b')
def symbols(line):return re.findall(r'(?:R\.string\.|R\.plurals\.|UiCopy0823\.|UiClarity0825\.)(\w+)',line)
for f in sorted(p.rglob('*.kt')):
 rel=f.relative_to(p).as_posix()
 body=text(f);lines=body.splitlines();owner='top'
 for n,line in enumerate(lines,1):
  line=line.strip()
  if not line or line.startswith(('//','*','import ','/*')):continue
  fn=re.search(r'\bfun\s+(?:[\w<>?.]+\.)?(\w+)\s*\(',line)
  if fn:owner=fn[1];locs[owner].append(f'{rel}:{n}')
  for target in re.findall(r'\b([A-Z]\w+)\s*\(',line):
   if target!=owner:users[target].add(owner)
  for dep in re.findall(r'R\.(?:drawable|mipmap|raw)\.(\w+)',line):refs[dep].add(f'{rel}:{n}')
  if f.name not in ('Nav.kt','MainActivity.kt','QaHooks.kt'):
   for path in re.findall(r'\b(?:Screen|Tab)\.[A-Z0-9_]+',line):paths[path].add(f'{rel}:{n}')
  matches=list(dict.fromkeys(buttons.findall(line)))
  if matches and not fn and not rel.endswith('QaHooks.kt'):
   s=' '.join(lines[n-1:n+3])
   tag=re.search(r'testTag\("([^"]+)"',line)
   controls.append([rel,str(n),owner,' '.join(matches),tag[1] if tag else '',' '.join(dict.fromkeys(symbols(s)))[:115],line[:180]])
def parents(name,seen=frozenset()):
 if name in lookup:return set(lookup[name])
 if name in seen or len(seen)>=7:return set()
 result=set()
 for x in sorted(users[name]):
  if len(users[name])>15:break
  result.update(parents(x,seen|{name}))
 return result
rows=[]
for rel,n,owner,kind,tag,labels,expr in controls:
 around=','.join(sorted(parents(owner))) or 'Общий элемент / проверить путь'
 rows.append([rel+':'+n,around,owner,kind,tag,labels,expr,'Найден в коде. Доступность через экран отдельно не доказана.'])
write('controls.csv',['ID','Возможные маршруты','Компонент','Элемент или событие','Тег','Ключи строк','Исходный фрагмент','Уровень проверки'],rows)
write('routes.csv',['Маршрут','Обработчик','Файл','Статические ссылки на маршрут','Проверка'],[[key,v,' | '.join(locs[v]),' | '.join(sorted(paths[key])),'по коду'] for key,v in routes.items()])
images=[]
for f in sorted(src.rglob('*')):
 if not f.is_file():continue
 rel=f.relative_to(src).as_posix()
 vector=f.suffix=='.xml' and any(t in rel for t in ('/drawable','/mipmap'))
 if vector or f.suffix.lower() in ('.webp','.avif','.jpg','.jpeg','.png','.gif','.svg'):
  if vector:
   try:
    for elem in ET.parse(f).iter():
     for val in elem.attrib.values():
      if val.startswith(('@drawable/','@mipmap/')):refs[val.split('/')[1]].add(rel)
   except: pass
  batch='VECTOR' if vector else ('SCENE' if any(s in rel.lower() for s in ('horizon','mosque','tasbih','scenic','scene','sky','landscape','medina','mecca')) else 'OTHER')
  images.append([rel,batch,f.stat().st_size,f.stem])
for i in images:i.extend([' | '.join(sorted(refs[i[3]]))[:1600]])
write('images.csv',['ID','batch','bytes','resource','Статические ссылки'],images)
print(collections.Counter(r[1] for r in images))
langs=['','-ru','-az','-kk','-ky','-tg','-tr','-uz']
res={}
for lang in langs:
 values={}
 for f in (src/'res'/('values'+lang)).glob('*.xml'):
  for e in ET.parse(f).getroot():
   if e.tag in ('string','plurals','string-array') and e.get('translatable')!='false':
    values[e.get('name')]=' '.join(e.itertext()).strip()
 res[lang]=values
problems=[]
for lang in langs[1:]:
 for key,x in res[''].items():
  y=res[lang].get(key)
  fmt=lambda st:sorted(re.findall(r'%\d+\$[dsf]',st))
  category='missing' if y is None else 'empty' if not y else 'format' if fmt(x)!=fmt(y) else None
  if category:problems.append([lang,key,category,x[:175],str(y)[:175]])
write('translation_checks.csv',['Locale','key','status','default','actual'],problems)
print('Localized keys',[(k,len(v)) for k,v in res.items()])
