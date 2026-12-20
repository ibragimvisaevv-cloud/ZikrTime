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
jobs=[l.split() for l in Path('package/inputs.txt').read_text().splitlines() if l.strip()]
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
different={p for p in set(a)|set(b) if a.get(p)!=b.get(p)}
print('ASSETS',len(a),len(b),'DIFF',different)
assert len(b)==len(a)==1484 and different=={'assets/dexopt/baseline.prof'}
print("IDENTICAL ASSETS",len(a)-len(different))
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
c=d/'cities'
entries=read(c/'comparison.csv')
assert len(entries)==438 and len(set(v['id'] for v in entries))==146
assert all(v['status']=='matched' and not v['issues'] for v in entries)
assert all(set(v['phase'] for v in entries if v['id']==city)=={'day','reopen','tomorrow'}for city in set(v['id']for v in entries))
for part in set(str(v['part'])for v in entries):
    assert (c/part/'ondevice.txt').read_text().split()[0]==digest
for key,n in [('widget_six',292),('alarm_minute',292),('next_matches_jvm',438),('city_persisted',146)]:
    assert sum(v[key]=='ok' for v in entries)==n
for v in entries:
    for key in ['fajr','sunrise','dhuhr','asr','maghrib','isha']:
        assert v[key]==v[key+'_jvm']
print('CITIES',len(entries),len(set(v['id']for v in entries)))
summaryfile('city-ui-59.csv',list(entries[0].keys()),[list(x.values())for x in entries])
ordered=[]
for v in sorted(entries,key=lambda r:(r['ru'],r['date'],r['phase'])):
    phase={'day':'Выбор','reopen':'После перезапуска','tomorrow':'Новый день'}[v['phase']]
    more=['Да'if v[k]=='ok'else '—'for k in ['widget_six','alarm_minute']]
    ordered.append([v['ru'],v['id'],v['date'],phase,'Совпало',v['next_prayer'],*[v[k]for k in ('fajr','sunrise','dhuhr','asr','maghrib','isha')],*more,v['source'],v['zone']])
summaryfile('cities-59.csv',['Город','ID','Дата','Состояние','Сверка шести времён','Следующая молитва','Фаджр','Восход','Зухр','Аср','Магриб','Иша','Сверен виджет','Сверена постановка','Источник на экране','Часовой пояс'],ordered)
tested=[]
captures=['09-home','15-limits','16-audio','18-first-sura','19-schedule','20-choose-source']
for name in ['57-to-59-API-35','58-to-59-API-35','59-to-59-API-34','59-to-59-API-36']:
    folder=d/'signed'/name
    data=json.loads((folder/'actions.json').read_text())
    assert any(z['action']=='complete' and z['version']==59 and z['ordinary'] for z in data)
    assert any(z['action']=='apk-bytes'and z['installed']==z['artifact']==digest for z in data)
    assert not any(z['action']=='failure' for z in data)
    update=name[0:2]!='59'
    if update:
        assert any(z['action']=='upgrade-verified' and z['same_uid'] and z['same_install_time'] and z['persisted_user_mark']and not z['onboarding_repeated']for z in data)
        for shot in ['12-confirmed-before-upgrade','14-preserved-after-upgrade','22-persisted']:
            src=folder/(shot+'.png')
            shutil.copyfile(src,q/'screens'/(name+'-'+src.name))
    if name.endswith('36'):
        for shot in captures:shutil.copy(folder/(shot+'.png'),q/'screens')
    shutil.copyfile(folder/'actions.json',q/'records'/(name+'.json'))
    tested.append([name,'Обновление' if update else 'Чистая установка','Да','Да','Да'if update else'—','Да'if update else'—','Да',digest])
summaryfile('installation-59.csv',['Профиль','Тип','Грозный','Повторный вход','Сохранение UID и даты установки','Сохранение отметки','Лимиты, аудио, Коран, источник','Установленный SHA-256'],tested)
print('INSTALLED',len(tested))
tz=dt.timezone(dt.timedelta(hours=3))
msk=dt.datetime.now(tz)
start=dt.datetime(2026,12,19,23,1,34,tzinfo=tz)
elapsed=int((msk-start).total_seconds())
clock=f"{elapsed//3600} ч {(elapsed//60)%60:02d} мин {elapsed%60:02d} с"
units=[]
for item in sorted((d/'proof').rglob("TEST*.xml")):
    root=ET.parse(item).getroot()
    for test in root.findall('testcase'):
        assert test.find('failure')is None and test.find('error')is None
        units.append([test.get('classname'),test.get('name'),'Не запускался в 59'if test.find('skipped')is not None else'Пройден',test.get('time')])
assert len(units)>=273
skips=[u for u in units if u[2]!='Пройден']
print('TESTS',len(units),skips[:2])
ex=next((d/'export').rglob('*RegionalCalendarExportTest*.xml'))
extra=ET.parse(ex).getroot()
assert all(int(extra.get(k,'0'))==0 for k in ('skipped','failures','errors')) and extra.get('tests')=='1'
assert len(skips)==1 and skips[0][1]=='exportPublishedApiRows'
skips[0][2]='Пройден отдельно в 50558983901'
skips[0][3]=extra.find('testcase').get('time')
api=read(d/'export'/'compare-exports.csv')
print('EXPORT',len(api),sum(x['Совпадение']=='Да' for x in api))
assert len(api)==365 and len(set(v['Дата'] for v in api))==365
shutil.copyfile(d/'export'/'compare-exports.csv',q/'records/compare-exports.csv')
summaryfile('tests-59.csv',['Класс','Тест','Итог','Секунды'],units)
latest=json.loads(sp.check_output(['gh','run','list','-L','450','--created','>=2026-12-19T23:59:00Z','--json','name,headBranch,headSha,createdAt,updatedAt,startedAt,conclusion,databaseId,status,url']))
stamp=lambda v:dt.datetime.fromisoformat(v.replace('Z','+00:00')).astimezone(tz).strftime('%Y-%m-%d %H:%M:%S') if v else ''
tracked={int(t[0]) for t in jobs}
tracked.update({50556986324,50556930821,50557346135,50557931579,50557974285,50558041152,50558258143,int(os.environ['GITHUB_RUN_ID'])})
timeline=[[stamp(v['createdAt']),stamp(v['startedAt']),stamp(v['updatedAt']),v['name'],v['headBranch'],v['conclusion']or v['status'],v['headSha'],v['url']]for v in sorted(latest,key=lambda k:k['createdAt'])if v['databaseId']in tracked]
summaryfile('ci-59.csv',['Создано МСК','Старт МСК','Последнее изменение МСК','Название','Ветка','Статус на срезе','Commit','GitHub'],timeline)
print('TIMELINE',len(timeline))
report=Path('package/summary.md').read_text()
for k,v in {'TIME':clock,'WHEN':msk.strftime('%d.%m.%Y %H:%M:%S'),'DIGEST':digest,'ASSETCOUNT':len(a)-len(different),'SIZE':new.stat().st_size,'UNIT':len(units)-len(skips),'SKIP':len(skips)}.items():
    report=report.replace('##'+k+'##',str(v))
prior=q/'README.md'
prior.rename(q/'README-58.md')
prior.write_text(report)
def table(name,title,source,widths,position,height=50):
    ws=wb.create_sheet(name,position)
    data=list(csv.reader((q/'records'/source).open(encoding='utf-8-sig')))
    ws.sheet_view.showGridLines=False
    ws.sheet_view.zoomScale=85
    ws.freeze_panes='C3'
    ws.sheet_properties.pageSetUpPr.fitToPage=True
    ws.sheet_properties.tabColor="156753"
    ws.merge_cells(start_row=1,start_column=1,end_row=1,end_column=len(widths))
    ws.cell(1,1,title)
    ws.cell(1,1).fill=PatternFill("solid",fgColor="123F37")
    ws.cell(1,1).font=Font(name='Calibri',size=15,bold=True,color="FFFFFF")
    ws.cell(1,1).alignment=Alignment(indent=1,vertical='center',wrap_text=True)
    ws.row_dimensions[1].height=47
    for j,w in enumerate(widths,1):ws.column_dimensions[get_column_letter(j)].width=w
    for i,line in enumerate(data,2):
        ws.row_dimensions[i].height=height if i>2 else 40
        for j,t in enumerate(line,1):
            c=ws.cell(i,j)
            c.value=t
            c.data_type='s'
            good=t in ('Да','Пройден','Совпало','Проверено')
            bg="246451" if i==2 else ("D7F2DF" if good else ("EFF5F1" if i%2 else "FFFFFF"))
            c.fill=PatternFill('solid',fgColor=bg)
            c.font=Font(name="Calibri",size=11,color="FFFFFF"if i==2 else "193F38",bold=i==2 or good)
            c.alignment=Alignment(wrap_text=True,vertical='center',indent=1)
    ws.auto_filter.ref=f'A2:{get_column_letter(len(widths))}{len(data)+1}'
    ws.print_title_rows='1:2'
    return ws
rows=[l.split('|')for l in Path('package/current.txt').read_text().splitlines()if l.strip()]
rows.append(['Журнал','Начало 19.12.2026 в 23:01:34 МСК','Выгрузка '+msk.strftime('%d.%m.%Y %H:%M:%S'),'Время от старта '+clock+'. Время параллельных задач не суммируется.','Вся работа'])
summaryfile('scope-59.csv',['Раздел','Проверка','Источник данных','Результат и границы','Версия'],rows)
wb=load_workbook(q/'Registry.xlsx')
table('Сборка 59','ZikrTime  ·  0.8.28 (59)   /   Первые четыре листа относятся к 59. Далее приведён исходный аудит 57 и 58.', 'scope-59.csv',[31,39,45,81,29],0,82)
table('Установка 59','Подпись и сохранность данных при установке','installation-59.csv',[26,28,21,23,28,28,30,55],1,62)
table('Города 59','Наблюдения на подписанном APK 59. Прочерк означает, что повторный замер после перезапуска не предусмотрен для этого поля.','cities-59.csv',[24,27,19,24,20,28,13,13,13,13,13,13,20,20,66,34],2)
table('Тесты 59','Тесты 59. 272 штатных и один отдельный экспорт по Грозному','tests-59.csv',[65,65,28,16],3)
log=wb['Время']
for a1,a2 in [
    ('2026-12-20 03:07:31','Завершена независимая проверка обоих загруженных архивов сборки 58.'),
    ('2026-12-20 03:11:33','Сборка 59 проверена по сертификату, контрольной сумме и итогам автоматических тестов.'),
    ('2026-12-20 03:13:34','Сравнение подписанных файлов выявило отличие только в служебном профиле среди 1 484 записей assets.'),
    ('2026-12-20 03:16:26','Проверка переключателя состояний городов на записанной базовой выборке, 360 и 1280 пикселей.'),
    ('2026-12-20 03:17:50','Подтверждена проверка 438 состояний городов и обоих обновлений до подписанной 59.'),
    ('2026-12-20 03:22:19','Получено подтверждение восстановления вопросов и баланса после перезапуска на установочном файле.'),
    ('2026-12-20 03:23:15','Проверено декодирование всех 438 снимков из подписанного APK в локальной галерее на двух ширинах.'),
    ('2026-12-20 03:26:29','В подписанных сборках сопоставлены отказы Android 12 и подтверждено резервное сообщение в 59.'),
    ('2026-12-20 03:26:34','Закончена отдельная проверка выгрузки Грозного в 59. Все 365 дат совпали с предыдущей выгрузкой.'),
    (msk.strftime('%Y-%m-%d %H:%M:%S'),'Комплект сборки 59. С момента начала работы прошло '+clock+'. Сведения о новых запусках находятся в records/ci-59.csv.')
]:
    log.append([a1,a2])
    ix=log.max_row
    log.row_dimensions[ix].height=55
    for cell in log[ix]:
        cell.alignment=Alignment(wrap_text=True,vertical='center',indent=1)
        cell.fill=PatternFill("solid",fgColor="E2F4E9")
log.auto_filter.ref='A2:B'+str(log.max_row)
for sh in wb.worksheets:sh.sheet_view.tabSelected=False
wb.active=0
wb.save(q/'Registry.xlsx')
wb=load_workbook(q/'Registry.xlsx',read_only=True)
assert len(wb.worksheets)==16 and wb['Города 59'].max_row==440 and wb['Сценарии'].max_row>=153
print("WORKBOOK",[(s.title,s.max_row)for s in wb.worksheets])
import markdown
page=Path('package/index.html').read_text().replace('__SOURCES__',repo+'/actions/runs/'+os.environ['GITHUB_RUN_ID'])
page=page.replace('##INC##',markdown.markdown((q/'INCIDENT.md').read_text())).replace('##SUMMARY##',markdown.markdown(report,extensions=['extra']))
page=page.replace('##PICTURES##',''.join(f'<a href="screens/{n}.png"><img alt="{s}" src="screens/{n}.png"><strong>{s}</strong></a>'for n,s in zip(captures,['Главная','Лимиты','Аудио','Чтение','Расписание','Источник'])))
page=page.replace('##BEFORE##',''.join(f'<a href="screens/{v}-to-59-API-35-{n}.png"><img alt="{v} {s}" src="screens/{v}-to-59-API-35-{n}.png"><strong>{v} · {s}</strong></a>' for v in ['57','58']for n,s in [('12-confirmed-before-upgrade','До'),('14-preserved-after-upgrade','После'),('22-persisted','Перезапуск')] ))
page=page.replace('__OBSERVATIONS__',json.dumps(ordered,ensure_ascii=False).replace('</','<\\/'))
assert '##' not in page and '__OBSERVATIONS__' not in page
(q/'index.html').write_text(page)
for f in ['source-commit.txt','data-digests.csv','signer.txt','package.txt']:
    p=next((d/'proof').rglob(f))
    shutil.copyfile(p,q/'records'/('59-'+f))
assert 'dd07a98cf6462f83bbc15f7e95aef8cb90df57dd' in (q/'records/59-source-commit.txt').read_text()
assert '7ae126783c9417f9feeb15e05498eec466f97705f8b1831b4393754108502ccf' in (q/'records/59-signer.txt').read_text()
assert "versionCode='59'" in (q/'records/59-package.txt').read_text()
def compact(x):return json.dumps(x,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
source=Path('package/gallery.html').read_text()
display=[]
for id in sorted(set(v['id']for v in entries),key=lambda i:next(row['ru']for row in entries if row['id']==i)):
    screens=[]
    for phase,name in (('day','Сразу после выбора'),('reopen','После перезапуска'),('tomorrow','Новый день')):
        v=next(r for r in entries if r['id']==id and r['phase']==phase)
        path='cities/'+v['screenshot']
        assert (d/path).is_file()
        screens.append([name,'.'.join(reversed(v['date'].split('-'))),path])
    display.append([v['ru'],id,screens])
groups=[]
movies=[(p.relative_to(d).as_posix(),p.relative_to(d).as_posix())for p in sorted(d.rglob('*.mp4'))]
groups.append(['Видео',movies])
for folder,caption in [('limits/pauses','Пауза на Зухр'),('limits/continuity','Восстановление викторины'),('limits/first-attempt-launcher','Прерванный первый запуск'),('landscape','Кадрирование широкого фона'),('signed/59-to-59-API-34','Планшет Android 14'),('signed/59-to-59-API-36','Телефон Android 16'),('clock-evidence','Проверка службы будильника'),('release-clock','Проверка сигнала в подписанных APK')]:
    p=d/folder
    groups.append([caption,[(x.relative_to(p).as_posix(),x.relative_to(d).as_posix()) for x in sorted(p.rglob('*')) if x.is_file()and x.suffix in ('.png','.jpg','.md','.html','.csv')]])
(d/'index.html').write_text(source.replace('__CITIES__',compact(display)).replace('__META__',compact(groups)))
shutil.copyfile(q/'README.md',d/'README.md')
shutil.copyfile(q/'INCIDENT.md',d/'INCIDENT.md')
print("GALLERY",len(display),[(g[0],len(g[1]))for g in groups])
(d/'source-history.csv').write_text((q/'records/ci-59.csv').read_text())
for root in (d,q):
    files=sorted(p for p in root.rglob('*')if p.is_file()and p!=root/check)
    assert len(set(f.relative_to(root).as_posix().casefold() for f in files))==len(files)
    if root==d:assert not any(f.suffix.lower() in ('.apk','.jks','.keystore','.key') for f in files)
    with (root/check).open('w',encoding='utf-8')as stream:
        for f in files:stream.write(hash_file(f)+'  '+f.relative_to(root).as_posix()+'\n')
    sp.run(['sha256sum','-c','--quiet',check],cwd=root,check=True)
    print('MANIFEST',root,len(files),sum(f.stat().st_size for f in files))
with sync_playwright() as pw:
    chrome=pw.chromium.launch(executable_path=shutil.which("google-chrome"),args=['--disable-dev-shm-usage','--no-sandbox'])
    for width in [360,1280]:
        win=chrome.new_page(viewport={'width':width,'height':930})
        errors=[]
        win.on('pageerror',lambda e: errors.append(str(e)))
        win.goto((q/'index.html').resolve().as_uri())
        win.locator('#note').click()
        win.locator('#details').click()
        seen=win.evaluate('''() => [document.documentElement.scrollWidth,[...document.querySelectorAll("img")].filter(i=>i.naturalWidth>0).length,[...document.links].map(a=>a.getAttribute("href"))]''')
        bad=[s for s in seen[2] if not s.startswith(('http','#'))and not(q/s).is_file()]
        print('BROWSER',width,seen[:2],'missing',bad,'errors',errors)
        assert not bad and seen[:2]==[width,12] and not errors
        assert win.locator('#city59 option').count()==146
        win.locator('#filter59').fill('грозный')
        assert 'Грозный' in win.locator('#title59').inner_text() and win.locator('#six59 b').count()==6
        snapshot=win.locator('#six59 b').all_inner_texts()
        win.locator('#phase59').select_option(value='После перезапуска')
        assert snapshot==win.locator('#six59 b').all_inner_texts()
        today=win.locator('#title59').inner_text()
        win.locator('#phase59').select_option(value='Новый день')
        assert today!=win.locator('#title59').inner_text()
        win.locator('#filter59').fill('no-such-id-here')
        assert not win.locator('#card59').is_visible()
        win.locator('#filter59').fill('')
        for phase in ['Выбор','После перезапуска','Новый день']:
            win.locator('#phase59').select_option(value=phase)
            state=win.evaluate('''() => {
              const c=document.getElementById("city59");let count=0,maxW=0;
              for(const opt of c.options){c.value=opt.value;c.dispatchEvent(new Event('change'));
              const values=[...document.querySelectorAll('#six59 b')].map(e=>e.textContent);
              if(values.length===6&&values.every(t=>/^[0-2]?[0-9]:[0-5][0-9]$/.test(t)))++count;
              maxW=Math.max(maxW,document.documentElement.scrollWidth)}
              return [count,maxW];
            }''')
            print("SELECTOR",width,phase,state)
            assert state==[146,width]and not errors
        for href in ['bank.html','ZikrTime-58-All-Cities.html']:
            win.goto((q/href).resolve().as_uri())
            win.wait_for_load_state('domcontentloaded')
            print("QUICK",href,len(win.locator('body').inner_text()),errors[:3])
            assert len(win.locator('body').inner_text())>400 and not errors
        win.goto((d/'index.html').resolve().as_uri())
        win.locator('#choose').wait_for()
        assert win.locator('#choose option').count()==146
        win.locator('#search').fill('грозный')
        assert win.locator('#show img').count()==3
        win.locator('#search').fill('')
        win.locator('#updates details summary').first.click()
        targets=win.evaluate('''() => [...document.links].map(el=>el.getAttribute("href"))''')
        bad=[s for s in targets if not(d/s).is_file()]
        assert not bad,bad[:10]
        stats=win.evaluate('''async () => {
             let n=0,failed=[],mx=0;
             for(const item of Array.from(document.querySelector('#choose').options)){
                 document.getElementById('choose').value=item.value;selectCity();
                 for(let img of document.querySelectorAll('#show img')){
                   try{await img.decode();if(img.naturalWidth>0)n++;else failed.push(img.src)}
                   catch(e){failed.push(img.src)}
                 }
                 mx=Math.max(mx,document.documentElement.scrollWidth)
             }
             return [n,mx,failed.slice(0,5)]
        }''')
        print('VISUAL FILES',width,stats,errors[:2])
        assert stats==[438,width,[]] and not errors
        win.close()
    chrome.close()
