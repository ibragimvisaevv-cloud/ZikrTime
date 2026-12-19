from pathlib import Path
import csv,html,datetime as dt, json,shutil,re,collections as C,os,hashlib
import xml.etree.ElementTree as ET
import xlsxwriter
from openpyxl import load_workbook
d=Path("deliver")
o=Path("owner")
r=d/'records'
r.mkdir(exist_ok=True)
def write(file,fields,rows):
    with open(r/file,'w',encoding='utf-8-sig',newline='')as stream:
        w=csv.writer(stream)
        w.writerow(fields)
        for row in rows:
            assert len(fields)==len(row),(len(fields),row)
            w.writerow(row)
def rows(path):
    with open(path,encoding='utf-8-sig',newline='')as s:return list(csv.reader(s))
def tab(file):return [l.split('|')for l in (o/file).read_text('utf-8-sig').strip().splitlines()if l.strip()]
def compact(x):return json.dumps(x,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
url='https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/'
profiles={v[0]:v[1:]for v in tab('profiles.txt')}
cases=[]
for i,row in enumerate(tab('cases.txt'),1):
    entry,start,action,expect,before,priority,fix,after,code,run=row
    result,kind,device,release=profiles[code]
    cases.append([f'ZT-{i:03d}',entry,result,action,start,expect,before,priority,fix,after,kind,device,release,url+run])
assert len(set(rec[1] for rec in cases))==len(cases)
write('scenarios.csv',['ID','Экран и вход','Статус','Действие','Исходное состояние','Ожидается','До или первое наблюдение','Приоритет','Поправка или проверка','Результат повтора','Как проверено','Устройство','Сборка','Доказательство'],cases)
print('SCENARIOS',len(cases),dict(C.Counter(v[2]for v in cases)))
agents=tab('team.txt')
assert len(agents)==len(set(a[0]for a in agents))==35
write('team.csv',['Исполнитель','Участок и результат'],agents)
tz=dt.timezone(dt.timedelta(hours=3))
msk=lambda st:dt.datetime.fromisoformat(st.replace('Z','+00:00')).astimezone(tz).strftime('%Y-%m-%d %H:%M:%S') if st else ''
cutoff=dt.datetime.now(tz)
jlog=json.loads((d/'runs-current.json').read_text())
rr=[]
for item in sorted(jlog,key=lambda x:x['createdAt']):
    b=item['headBranch']
    if not any(t in b.lower()for t in ('dec','audit','calendar','ios-audit'))and item['databaseId'] not in {int(v[-1].split('/')[-1])for v in cases}:continue
    rr.append([msk(item['createdAt']),msk(item['startedAt']),msk(item['updatedAt']),item['name'],b,item['conclusion']or item['status'],item['headSha'],item['url']])
write('ci.csv',['Создано МСК','Старт МСК','Изменено МСК','Проверка','Ветка','Статус на срезе','Commit','GitHub'],rr)
print('RUNS',len(rr),rr[0][:3],rr[-1][:3])
checkpoints=tab('journal.txt')
checkpoints.append([cutoff.strftime('%Y-%m-%d %H:%M:%S'),'Выгрузка текущего реестра, сверка приложений и проверка автономного просмотра.'])
write('journal.csv',['Московское время','Контрольная точка'],checkpoints)
idx=d/'inventory'/'integrated'
base=d/'inventory'/'base'
controls=rows(idx/'controls.csv')
visible=C.defaultdict(set)
taps=C.defaultdict(set)
def path(f):return f.relative_to(d).as_posix()
for f in list(d.glob('gallery/58-*/*.xml'))+list(d.glob('signed/*/*.xml'))+list(d.glob('forms/*.xml'))+list(d.glob('guide/*.xml'))+list(d.glob('limits/**/*.xml'))+list(d.glob('minimum/*.xml'))+list(d.glob('backgrounds/**/*.xml'))+list(d.glob('forms-first/*.xml'))+list(d.glob('proof/50547552093-daily-evidence/**/*.xml'))+list(d.glob('proof/50545743861-azkar-reading/**/*.xml'))+list(d.glob('proof/50541418566-audit-*/**/*.xml')):
    if '/57-to-58-' in path(f) and not re.match(r'^1[3-9]|^2[0-2]',f.name):continue
    try:root=ET.parse(f)
    except ET.ParseError:continue
    for v in root.iter('node'):
        key=v.get('resource-id')or''
        if key and not key.startswith('android:') and v.get('package')=='com.zikrtime.app':visible[key].add(path(f))
for f in list(d.glob('signed/*/actions.json'))+[d/'minimum/actions.json']:
    old='57-to-58-' in str(f)
    for act in json.loads(f.read_text()):
        if act.get('action')=='upgrade-installed':old=False
        if not old and act.get('action')=='tap':taps[act['key']].add(path(f))
for folder in [d/'forms-first',d/'proof/50551144274-all-topics',d/'forms',d/'guide',d/'proof/50547552093-daily-evidence',d/'proof/50541418566-audit-cycles',d/'proof/50541418566-audit-mixed',d/'proof/50545743861-azkar-reading']:
    for f in folder.rglob("tap-actions.jsonl"):
        for l in f.read_text().splitlines():
            if not l.strip():continue
            ev=json.loads(l)
            if ev.get('identifier'):taps[ev['identifier']].add(path(f))
hits=[]
for row in controls[1:]:
    tag=row[4]
    seen=sorted(visible.get(tag,()))
    acts=sorted(taps.get(tag,()))
    level='Запись касания по точному тегу' if acts else 'Тег найден на экране' if seen else 'Код. Нет отдельного подтверждения по тегу'
    hits.append([*row[:7],level,' | '.join(seen[:4]),' | '.join(acts[:4])])
write('controls.csv',controls[0]+['Примеры дерева экрана','Примеры действий'],hits)
print('STATIC',len(hits),dict(C.Counter(x[7]for x in hits)))
print('INVENTORY',len(rows(idx/'routes.csv'))-1,len(rows(idx/'images.csv'))-1)
from collections import defaultdict
pathlist={}
for route,label,casekeys,notes in tab("routes.txt"):
    assert route not in pathlist
    trial=[cases[int(v)-1] for v in casekeys.split(',')]
    pathlist[route]=[label,' · '.join(v[0]for v in trial),notes]
registered=rows(idx/'routes.csv')
assert set(pathlist)=={v[0] for v in registered[1:]} and len(registered)==34
write('routes.csv',['Маршрут','Экран','Связанные проверки','Ограничения и охват','Обработчик','Файл','Ссылки из кода'],[[rec[0],*pathlist[rec[0]],*rec[1:4]] for rec in registered[1:]])
tagged=[h for h in hits if h[4]]
tags=sorted(set(h[4]for h in tagged))
def like(key):
    # Treat a dynamic match only as a candidate. It cannot establish a click.
    bits=re.split(r'\$\{[^}]+\}|\$[a-zA-Z_]\w*',key)
    return re.compile('^'+'.+?'.join(map(re.escape,bits))+'for f in sorted(d.rglob('*.mp4')):
    if '/signed/' in '/'+path(f):cat='Основной подписанный APK'
    elif path(f).startswith('minimum/'):cat='Android 8, отладочный APK'
    elif any(x in path(f) for x in ('50534300660','before-57')):cat='До исправлений'
    elif path(f).startswith('limits/'):cat='Лимиты'
    else:cat='Проверки разделов'
    links.append([cat,f.stem,path(f),f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest()])
write('recordings.csv',['Раздел','Сценарий','Видео в полном архиве','Байт','SHA-256'],links)
raw=[]
for f in sorted((d/'proof').glob('50541056872-dec-visual/screens/*')):
    if f.suffix.lower() in ['.png','.jpg']:raw.append([f.stem,path(f)])
assert len(raw)>=10,len(raw)
write('widgets.csv',['Кадр','Путь в полном архиве'],raw)
print('WIDGETS',len(raw),'RECORDINGS',len(links))
signed=[]
for f in sorted((d/'signed').glob('*/actions.json')):
    for rec in json.loads(f.read_text()):
        if rec['action']=='apk-bytes':
            assert rec['installed']==rec['artifact']
            signed.append([f.parent.name,rec['file'],rec['installed'],rec['artifact'],path(f)])
assert len(signed)==4
write('installed.csv',['Профиль','Пакет','На устройстве SHA-256','Исходный SHA-256','Запись'],signed)
tests=[]
for f in sorted((d/'build-58').rglob("TEST*.xml")):
    t=ET.parse(f).getroot()
    for c in t.findall("testcase"):
        skip=c.find("skipped") is not None
        assert c.find('failure')is None and c.find('error')is None
        tests.append([c.get('classname'),c.get('name'),'Отдельный прогон 50553323680'if skip else'Прошёл',c.get('time'),path(f)])
assert len(tests)==273
write('unit.csv',['Класс','Тест','Статус','Секунды','Исходный XML'],tests)
bk=xlsxwriter.Workbook(d/'Registry.xlsx',{'strings_to_urls':False,'strings_to_formulas':False})
brand=bk.add_format({'bg_color':'#103D37','font_color':'#FFFFFF','font_size':17,'bold':True,'valign':'vcenter','indent':1})
hdr=bk.add_format({'bg_color':'#226354','font_color':'#FFFFFF','bold':True,'text_wrap':True,'align':'left','valign':'vcenter','indent':1})
def formatstyle(bg,fg,bold=False,uline=False):
    return bk.add_format({'bg_color':bg,'font_color':fg,'text_wrap':True,'valign':'vcenter','indent':1,'font_size':10,'bold':bold,'underline':uline})
odd=formatstyle('#F1F6F4','#253E3B')
even=formatstyle('#FFFFFF','#253E3B')
gold=formatstyle('#FFF1D6','#734518',True)
green=formatstyle('#DCF5E8','#145949',True)
link=formatstyle('#EAF2FA','#215490',False,True)
def sheet(label,explain,file,widths,height,freeze=2):
    entries=rows(file)
    ws=bk.add_worksheet(label)
    ws.freeze_panes(2,freeze)
    ws.set_zoom(85)
    ws.hide_gridlines(2)
    ws.set_landscape()
    ws.set_tab_color('#14594C')
    ws.set_row(0,42)
    ws.merge_range(0,0,0,max(1,min(7,len(widths)-1)),explain,brand)
    ws.set_row(1,34)
    for col,name in enumerate(entries[0]):
        ws.write(1,col,name,hdr)
        ws.set_column(col,col,widths[col] if col<len(widths)else 34)
    for i,rec in enumerate(entries[1:],2):
        ws.set_row(i,height)
        for j,v in enumerate(rec):
            style=odd if i%2 else even
            if v in ['Проверено','Прошёл']:style=green
            if v in ['Частично','Открыто','По коду','Инцидент','Критично']:style=gold
            if v.startswith('https://github.com/')and len(v)<1200:ws.write_url(i,j,v,link,'Открыть запуск')
            else:ws.write(i,j,v,style)
    if len(entries)>1:ws.autofilter(1,0,len(entries),len(entries[0])-1)
sheet('Сценарии','01    /    ZikrTime  ·  Проверки по сценариям',r/'scenarios.csv',[13,33,18,40,31,34,41,17,42,61,34,30,29,25],78)
sheet('Экраны','02    /    Маршруты в сборке 58',r/'routes.csv',[35,29,60,67,30,44,80],72)
sheet('Обработчики','03    /    Строки кода и найденные точные теги',r/'controls.csv',[42,36,33,32,33,36,85,40,74,63],81)
sheet('Ресурсы','04    /    Файлы из поставки Android',idx/'images.csv',[65,15,15,35,100],48)
sheet('Тесты','05    /    272 в сборке  ·  один запущен отдельно',r/'unit.csv',[60,54,37,15,75],42)
sheet('Подпись','06    /    Сверка пакетов до и после установки',r/'installed.csv',[30,17,49,49,58],60)
sheet('Время','07    /    Контрольные точки, Москва',r/'journal.csv',[29,130],44,1)
sheet('Запуски','08    /    GitHub Actions  ·  исходы на момент выгрузки',r/'ci.csv',[26,26,26,63,38,19,53,24],44,1)
sheet('Участники','09    /    Разделение работ',r/'team.csv',[32,120],41,1)
sheet('Записи','10    /    Видеозаписи в полном архиве',r/'recordings.csv',[32,36,70,19,76],47,1)
sheet('Теги','11    /    Уникальные теги. Совпадение по шаблону требует ручной сверки',r/'tags.csv',[42,30,14,54,67,67,66],64)
sheet('Изображения','12    /    Проверка всех графических ресурсов',r/'asset-images-104.csv',[33,42,37,48,53,49,42,45,43,38,53,65,57,62,70],108)
bk.close()
wb=load_workbook(d/'Registry.xlsx',read_only=True)
assert len(wb.worksheets)==12 and wb['Сценарии'].max_row==len(cases)+2
print('EXCEL',[(sheet.title,sheet.max_row)for sheet in wb.worksheets])
page=(o/'index.html').read_text()
for key,val in {'CASES':cases,'VIDEOS':links,'WIDGETS':raw,'TIME':checkpoints,'PEOPLE':agents,'NUMS':dict(C.Counter(x[2]for x in cases))}.items():page=page.replace('__'+key+'__',compact(val))
(d/'index.html').write_text(page)
print('UPDATED',cutoff.isoformat())
) if len(bits)>1 and sum(map(len,bits))>=4 else None
records=[]
for tag in tags:
    rg=like(tag)
    candidates=sorted(s for s in visible.keys()|taps.keys() if rg and rg.fullmatch(s))
    state='Касание по тегу' if tag in taps else 'Найден в дереве' if tag in visible else 'Совпадает с шаблоном' if candidates else 'Нет точного наблюдения'
    data=[h for h in tagged if h[4]==tag]
    records.append([tag,state,len(data),' | '.join(h[0]for h in data),' | '.join(sorted(visible.get(tag,()))[:3]),' | '.join(sorted(taps.get(tag,()))[:3]),' | '.join(candidates[:6])])
write('tags.csv',['Тег из кода','Наблюдение','Строк','Вхождения в коде','Примеры дерева','Примеры касаний','Примеры по шаблону, требуют ручной сверки'],records)
print("TAGS",len(tagged),len(records),dict(C.Counter(v[1] for v in records)))
assert len(records)==360 and len(tagged)==383
for source in ['asset-images-104.csv','remote-images.csv']:
    shutil.copyfile(d/'images'/source,r/source)
assert len(rows(r/'asset-images-104.csv'))==105
print("RESOURCE HEADER",rows(r/'asset-images-104.csv')[0])
links=[]
for f in sorted(d.rglob('*.mp4')):
    if '/signed/' in '/'+path(f):cat='Основной подписанный APK'
    elif path(f).startswith('minimum/'):cat='Android 8, отладочный APK'
    elif any(x in path(f) for x in ('50534300660','before-57')):cat='До исправлений'
    elif path(f).startswith('limits/'):cat='Лимиты'
    else:cat='Проверки разделов'
    links.append([cat,f.stem,path(f),f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest()])
write('recordings.csv',['Раздел','Сценарий','Видео в полном архиве','Байт','SHA-256'],links)
raw=[]
for f in sorted((d/'proof').glob('50541056872-dec-visual/screens/*')):
    if f.suffix.lower() in ['.png','.jpg']:raw.append([f.stem,path(f)])
assert len(raw)>=10,len(raw)
write('widgets.csv',['Кадр','Путь в полном архиве'],raw)
print('WIDGETS',len(raw),'RECORDINGS',len(links))
signed=[]
for f in sorted((d/'signed').glob('*/actions.json')):
    for rec in json.loads(f.read_text()):
        if rec['action']=='apk-bytes':
            assert rec['installed']==rec['artifact']
            signed.append([f.parent.name,rec['file'],rec['installed'],rec['artifact'],path(f)])
assert len(signed)==4
write('installed.csv',['Профиль','Пакет','На устройстве SHA-256','Исходный SHA-256','Запись'],signed)
tests=[]
for f in sorted((d/'build-58').rglob("TEST*.xml")):
    t=ET.parse(f).getroot()
    for c in t.findall("testcase"):
        skip=c.find("skipped") is not None
        assert c.find('failure')is None and c.find('error')is None
        tests.append([c.get('classname'),c.get('name'),'Отдельный прогон 50553323680'if skip else'Прошёл',c.get('time'),path(f)])
assert len(tests)==273
write('unit.csv',['Класс','Тест','Статус','Секунды','Исходный XML'],tests)
bk=xlsxwriter.Workbook(d/'Registry.xlsx',{'strings_to_urls':False,'strings_to_formulas':False})
brand=bk.add_format({'bg_color':'#103D37','font_color':'#FFFFFF','font_size':17,'bold':True,'valign':'vcenter','indent':1})
hdr=bk.add_format({'bg_color':'#226354','font_color':'#FFFFFF','bold':True,'text_wrap':True,'align':'left','valign':'vcenter','indent':1})
def formatstyle(bg,fg,bold=False,uline=False):
    return bk.add_format({'bg_color':bg,'font_color':fg,'text_wrap':True,'valign':'vcenter','indent':1,'font_size':10,'bold':bold,'underline':uline})
odd=formatstyle('#F1F6F4','#253E3B')
even=formatstyle('#FFFFFF','#253E3B')
gold=formatstyle('#FFF1D6','#734518',True)
green=formatstyle('#DCF5E8','#145949',True)
link=formatstyle('#EAF2FA','#215490',False,True)
def sheet(label,explain,file,widths,height,freeze=2):
    entries=rows(file)
    ws=bk.add_worksheet(label)
    ws.freeze_panes(2,freeze)
    ws.set_zoom(85)
    ws.hide_gridlines(2)
    ws.set_landscape()
    ws.set_tab_color('#14594C')
    ws.set_row(0,42)
    ws.merge_range(0,0,0,max(1,min(7,len(widths)-1)),explain,brand)
    ws.set_row(1,34)
    for col,name in enumerate(entries[0]):
        ws.write(1,col,name,hdr)
        ws.set_column(col,col,widths[col] if col<len(widths)else 34)
    for i,rec in enumerate(entries[1:],2):
        ws.set_row(i,height)
        for j,v in enumerate(rec):
            style=odd if i%2 else even
            if v in ['Проверено','Прошёл']:style=green
            if v in ['Частично','Открыто','По коду','Инцидент','Критично']:style=gold
            if v.startswith('https://github.com/')and len(v)<1200:ws.write_url(i,j,v,link,'Открыть запуск')
            else:ws.write(i,j,v,style)
    if len(entries)>1:ws.autofilter(1,0,len(entries),len(entries[0])-1)
sheet('Сценарии','01    /    ZikrTime  ·  Проверки по сценариям',r/'scenarios.csv',[13,33,18,40,31,34,41,17,42,61,34,30,29,25],78)
sheet('Экраны','02    /    Маршруты в сборке 58',idx/'routes.csv',[35,32,55,92,17],52)
sheet('Обработчики','03    /    Строки кода и найденные точные теги',r/'controls.csv',[42,36,33,32,33,36,85,40,74,63],81)
sheet('Ресурсы','04    /    Файлы из поставки Android',idx/'images.csv',[65,15,15,35,100],48)
sheet('Тесты','05    /    272 в сборке  ·  один запущен отдельно',r/'unit.csv',[60,54,37,15,75],42)
sheet('Подпись','06    /    Сверка пакетов до и после установки',r/'installed.csv',[30,17,49,49,58],60)
sheet('Время','07    /    Контрольные точки, Москва',r/'journal.csv',[29,130],44,1)
sheet('Запуски','08    /    GitHub Actions  ·  исходы на момент выгрузки',r/'ci.csv',[26,26,26,63,38,19,53,24],44,1)
sheet('Участники','09    /    Разделение работ',r/'team.csv',[32,120],41,1)
sheet('Записи','10    /    Видеозаписи в полном архиве',r/'recordings.csv',[32,36,70,19,76],47,1)
bk.close()
wb=load_workbook(d/'Registry.xlsx',read_only=True)
assert len(wb.worksheets)==10 and wb['Сценарии'].max_row==len(cases)+2
print('EXCEL',[(sheet.title,sheet.max_row)for sheet in wb.worksheets])
page=(o/'index.html').read_text()
for key,val in {'CASES':cases,'VIDEOS':links,'WIDGETS':raw,'TIME':checkpoints,'PEOPLE':agents,'NUMS':dict(C.Counter(x[2]for x in cases))}.items():page=page.replace('__'+key+'__',compact(val))
(d/'index.html').write_text(page)
print('UPDATED',cutoff.isoformat())
