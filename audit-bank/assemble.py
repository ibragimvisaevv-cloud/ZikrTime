#!/usr/bin/env python3
"""Build a self-contained audit from 57/58 assets, real JVM replay and API 31 protocol logs."""
from pathlib import Path
import collections, csv, hashlib, json, re, shutil
import unicodedata, urllib.parse
from datetime import datetime, timezone

OUT=Path("deliver")
OUT.mkdir(exist_ok=True)
dest=OUT/"screens"
dest.mkdir(exist_ok=True)
reports=OUT/"data"
reports.mkdir(exist_ok=True)
root=Path("audit-bank")
app=Path("app/src/main/assets/quiz")
evidence=Path("evidence")
ru=evidence/"ru"
others=evidence/"others"
langkeys="ru en az kk ky tg tr uz".split()
names={"ru":"Русский","en":"English","az":"Azərbaycanca","ky":"Кыргызча","kk":"Қазақша","tg":"Тоҷикӣ","tr":"Türkçe","uz":"O‘zbekcha"}
artifact={"ru":17333238392,"kk":17334230384,"en":17334140371,"uz":17334053600,"ky":17333608368,"tg":17333518644,"tr":17333449317,"az":17333263313}
def ui_url(lang):
    return "https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/"+("50546103244" if lang=="ru" else "50546683374")+"/artifacts/"+str(artifact[lang])
def read(p):
    return p.read_text(encoding="utf-8-sig")
def load(p):
    return json.loads(read(p))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
    with p.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f,delimiter="\t" if p.suffix==".tsv" else ","))
def unique(seq,keys):
    result={}
    for x in seq:
        key=tuple(x[k] for k in keys)
        assert key not in result,("duplicate",key)
        result[key]=x
    return result
def field(x):
    # Prevent spreadsheet software from treating exported content as formulas.
    s=str(x or '') if not isinstance(x,(int,float)) else str(x)
    return "'"+s if s.lstrip().startswith(('=','+','-','@')) else s
def table(path,head,data):
    with path.open("w",encoding="utf-8-sig",newline="") as h:
        w=csv.writer(h,delimiter=';')
        w.writerow(head)
        for row in data:
            assert len(row)==len(head),(path,len(row),len(head))
            w.writerow([field(x) for x in row])
def url(q):
    return q.get('source',{}).get('url') or ''
def ref(q):
    return q.get('source',{}).get('reference') or ''
def correct(q):
    return q['options'][q['answer']]
def changed(o,n):
    titles={"q":"вопрос","options":"варианты","answer":"ответ","info":"пояснение","source":"источник","arabic":"арабский текст","difficulty":"уровень","cat":"раздел","contentVersion":"версия"}
    diff=[titles.get(k,k) for k in sorted(set(o)|set(n)) if o.get(k)!=n.get(k)]
    return ', '.join(diff)
def normalize(x):
    return re.sub(r'\W+','',unicodedata.normalize("NFKC",x).casefold())
def qmap(path):
    bank=load(path)
    questions=bank["questions"]
    out={x["id"]:x for x in questions}
    assert len(questions)==len(out)==450,path
    return out, {c["id"]:c["name"] for c in bank["categories"]}
old={};new={};categories={};hashes=[]
newfiles={}
for lang in langkeys:
    file=lang+".json"
    old[lang],_=qmap(Path("before")/app/file)
    new[lang],categories[lang]=qmap(app/file)
    assert set(new[lang])==set(old[lang])==set(new['ru'])
    assert len({normalize(x['q']) for x in new[lang].values()})==450,lang
    assert collections.Counter(x["difficulty"] for x in new[lang].values())=={1:150,2:150,3:150}
    newfiles[lang]=sha(app/file)
    hashes.append([lang,sha(Path("before")/app/file),newfiles[lang]])
    for i,x in new[lang].items():
        y=new["ru"][i]
        assert old[lang][i]['answer']==x['answer']==0
        assert all(y.get(k)==x.get(k) for k in ('answer','cat','difficulty','contentVersion','arabic')),(i,lang)
        assert x["cat"] in categories[lang] and x.get('contentVersion',1)>0
        assert x['q'].strip() and x['info'].strip() and ref(x).strip()
        assert len({v.strip().casefold() for v in x['options'] if v.strip()})==4
        assert len(x['options'])==4 and type(x["answer"]) is int and x["answer"] in range(4)
        parsed=urllib.parse.urlparse(url(x))
        assert parsed.scheme=="https" and parsed.hostname and not parsed.username and not parsed.password
allids=list(new['ru'])
source_rows=[]
for i in allids:
    all_urls={url(new[lang][i]) for lang in langkeys}
    assert len(all_urls)==1
    link=next(iter(all_urls))
    host=urllib.parse.urlparse(link).hostname
    chapter=re.fullmatch(r"https://quranenc\.com/en/browse/russian_rwwad/(\d+)",link)
    if chapter:
        number=chapter.group(1)
        for lang in langkeys:
            assert number in re.findall(r"(\d{1,3}):\d+",ref(new[lang][i])),(lang,i,number)
        source_rows.append([i,ref(new["ru"][i]),link,host,'Да','Русский перевод суры '+number,'Номер суры совпадает на 8 языках','Прямой ссылки на аят нет'])
    else:
        source_rows.append([i,ref(new["ru"][i]),link,host,'Да','Один адрес для всех языков','Не применялось','Язык страницы не проверялся'])
assert len({r[2] for r in source_rows})==123 and sum(r[3]=='quranenc.com' for r in source_rows)==394
table(reports/'source-index.csv',['ID','Ссылка на издание','Веб-ссылка','Сайт','Адрес общий для 8 языков','Куда ведёт','Сверка с номером суры','Ограничение'],source_rows)
print("SOURCES 123 distinct URLs shared between eight languages, 394 references x 8 match the chapter URL")
changed_by={i:{lang:changed(old[lang][i],new[lang][i]) for lang in langkeys if new[lang][i]!=old[lang][i]} for i in allids}
diff={i for i in allids if changed_by[i]}
targets=load(root/"quiz-ids.json")
assert len(targets)==len(diff)==101 and set(targets)==diff
assert sum(len(c) for c in changed_by.values())==774
citation_only={i for i in diff if all(v=="источник" for v in changed_by[i].values())}
assert len(citation_only)==49
assert {i for i in diff if 'ru' not in changed_by[i]}=={i for i in diff if set(changed_by[i])=={'az'}} and len([i for i in diff if 'ru' not in changed_by[i]])==2
print("BANK",len(allids),len(diff),"sources only",len(citation_only),"localized edits",sum(map(len,changed_by.values())))
table(reports/"hashes.csv",["Язык","SHA-256 файла 57","SHA-256 файла 58"],hashes)
coverage=rows(others/"coverage.csv")
assert {x['lang'] for x in coverage}==set(langkeys)-{'ru'}
for r in coverage:
    assert r['sha256']==newfiles[r['lang']],(r['lang'],r['sha256'],newfiles[r['lang']])
    assert r['status']=='PASS' and r['attempts']=='202' and r['photos']=='303'
assert sha(Path("ui-ru")/app/"ru.json")==newfiles["ru"]
for t in ('preinstall','prelaunch','after'):
    state=read(ru/("route-proof-"+t+".txt"))
    assert "uid=0" in state and re.search(r'(?m)^enabled\s*$',state) and re.search(r'(?mi)^Active default network:\s*none\s*$',state)
    assert re.search(r'(?m)^eth0\s+DOWN',state) and 'IP -4' in state and 'IP -6' in state
    assert not re.search(r'(?m)^\s*(default|0\.0\.0\.0/0|::/0)( |$)',state)
manifests=list(ru.glob("*.apk.txt"))
assert len(manifests)==2 and all('android.permission.INTERNET' not in read(m) and m.stat().st_size>0 for m in manifests)
assert 'OK (2 tests)' in read(ru/'instrument.txt')
for i in targets:
    assert re.fullmatch('[a-z0-9_]+',i)
    for slot in ('prompt','feedback','source'):
        n=i+'-'+slot+'.jpg'
        src=ru/'quizproof'/n
        assert src.is_file() and src.read_bytes().startswith(b'\xff\xd8\xff'),n
        shutil.copyfile(src,dest/n)
ui=unique(rows(others/"attempts.csv")+rows(ru/"quizproof/items.tsv"),("lang","id","expectedPoint"))
assert len(ui)==1616
ui_data=[]
ui_in={}
for lang in langkeys:
    for i in targets:
        q=new[lang][i]
        checked=[]
        for point in (1,0):
            r=ui[lang,i,str(point)]
            assert r["status"]==r["finish"]==r["doubleTap"]=="PASS" and not r['error']
            assert r["pointsDelta"]==str(point) and r["answersDelta"]=='1' and r["minutesDelta"]=="0"
            if point:assert r["recreate"]=="PASS"
            order=r['order']
            pos=int(r['slot']); canonical=int(r['canonical'])
            assert sorted(order)==list("0123") and int(order[pos])==canonical
            assert int(canonical==q["answer"])==point
            assert r['reference']==ref(q) and int(r['infoChars'])==len(q['info'].encode('utf-16-le'))//2
            assert r['topic']==q['cat'] and int(r['level'])==q['difficulty']
            shown=' '.join(str(int(x)+1) for x in order)
            checked.append([pos+1,canonical+1,shown])
            ui_data.append([i,lang,'Верный' if point else 'Неверный',shown,pos+1,canonical+1,q['options'][canonical],
                            point,int(r["pointsDelta"]),int(r["answersDelta"]),int(r["minutesDelta"]),'Засчитано один раз',
                            'Пройдено' if point else 'Не проверялось','Совпало',r['reference'],ui_url(lang)])
        ui_in[lang,i]=checked
table(reports/'ui-attempts.csv',['ID','Язык','Проверка','Порядок на экране, номера из файла','Кнопка на экране','Вариант из файла','Ответ',
    'Ожидалось баллов','Начислено баллов','Прибавилось ответов','Прибавилось минут','Двойное нажатие','Пересоздание экрана','Пояснение','Источник','Архив экранов'],ui_data)
with Path('archive/data/screens.csv').open(encoding='utf-8-sig',newline='') as f:
    screen_rows=list(csv.DictReader(f,delimiter=';'))
assert len(screen_rows)==2424
screen_set=unique(screen_rows,('ID','Язык','Этап'))
groups=collections.defaultdict(list)
for i in targets:
    for lang in langkeys:
        for phase in ['Вопрос','Пояснение','Источник']:
            item=screen_set[i,lang,phase]
            path=Path(item['Расположение'])
            assert path.parent==Path('screens')/lang and path.suffix=='.jpg'
            checksum=sha(Path('archive')/path)
            assert checksum==item['SHA-256']
            if lang=='ru':assert sha(dest/path.name)==checksum
            groups[checksum].append(item)
assert len(groups)==2408
dupes=[]
different_ids=0
different_languages=0
for digest,values in groups.items():
    if len(values)<2:continue
    unique_langs=len({r['Язык'] for r in values})
    unique_id=len({r['ID'] for r in values})
    different_ids+=int(unique_id>1)
    different_languages+=int(unique_langs>1)
    paths=' · '.join(x['Расположение'] for x in values)
    print("MATCHING_SCREEN",paths)
    dupes.append([digest,len(values),unique_id,unique_langs,paths])
table(reports/'screen-matches.csv',['SHA-256','Кол-во файлов','Разных ID','Разных языков','Файлы в полном архиве'],dupes)
shutil.copyfile(Path('archive/data/screens.csv'),reports/'screens.csv')
print("SCREEN_MATCHES",len(dupes),"groups across distinct IDs",different_ids,"across distinct languages",different_languages)
flows={'ordinary':('Обычный',10),'topic-cards':('Тематические карточки',10),'review':('Повторение',0),'training':('Тренировка',0),
       'replay':('Повторная игра',0),'blocking-preview':('Викторина из лимитов',10)}
rounds=unique(rows(others/'rounds.csv')+[dict(lang='ru',**x) for x in rows(ru/'quizproof/rounds.tsv')],('lang','scenario'))
assert len(rounds)==48
flow_rows=[]
for lang in langkeys:
    for name,(title,earned) in flows.items():
        x=rounds[lang,name]
        assert x['status']=='PASS' and x['stage']=='RESULT'
        assert int(x['points'])==(2 if name=='training' else 3) and int(x['minutes'])==earned,x
        flow_rows.append([lang,title,name,x['scope'],x['ids'],x['answered'],x['points'],earned,x['minutes'],x['status'],ui_url(lang)])
table(reports/'ui-rounds.csv',['Язык','Сценарий','Код','Режим','ID вопросов','Ответов','Баллов','Ожидалось минут','Начислено минут','Проверка','Архив экранов'],flow_rows)
print("ANDROID",len(ui_data),"actions",len(flow_rows),"flows",len(list(dest.glob('*.jpg'))),"attached screenshots")

def replay_path(name):
    files=list((evidence/'jvm').rglob(name))
    assert len(files)==1,(name,files)
    return files[0]
jvm=unique(rows(replay_path('choices.tsv')),('lang','id','slot'))
assert len(jvm)==14400
choice_data=[]
active=collections.Counter()
position=collections.Counter()
for lang in langkeys:
    for i in allids:
        q=new[lang][i]
        order_seen=set()
        actual=0
        for slot in range(4):
            x=jvm[lang,i,str(slot)]
            pos=int(x['slot']); idx=int(x['canonical'])
            order=x['order']
            assert sorted(order)==list("0123") and int(order[pos])==idx
            order_seen.add(order)
            expected=int(q['answer']==idx)
            assert int(x['answer'])==q['answer'] and int(x['points'])==expected==int(x['expected'])
            assert x['double']==x['persisted']==x['explanation']=='PASS'
            assert x['answers']=='1' and x['minutes']=='0'
            actual+=int(x['points'])
            if expected:position[pos+1]+=1
            active[lang]+=1
            shown=' '.join(str(int(v)+1) for v in order)
            choice_data.append([i,lang,q['difficulty'],shown,pos+1,idx+1,q['options'][idx],correct(q),
                            expected,int(x['points']),int(x['answers']),int(x['minutes']),'Да','Да','Да'])
        assert len(order_seen)==1 and actual==1,(lang,i)
assert len(position)==4
table(reports/'all-choices.csv',['ID','Язык','Уровень','Порядок на экране, номера из файла','Кнопка на экране','Вариант из файла','Выбранный текст',
    'Правильный текст','Ожидалось баллов','Начислено баллов','Прибавилось ответов','Прибавилось минут','Защита от второго касания',
    'Порядок после восстановления','Пояснение и запись в истории'],choice_data)
rewards=rows(replay_path("rewards.tsv"))
assert len(rewards)==1200
touched=collections.Counter()
for x in rewards:
    assert x["points"]==x["answers"]=="3" and x["minutes"]=="10" and x['persisted']=='PASS'
    ids=x['ids'].split('|')
    assert len(ids)==len(set(ids))==3
    for i in ids:
        assert new[x['lang']][i]['difficulty']==int(x['level'])
        touched[x['lang'],i]+=1
assert len(touched)==3600 and set(touched.values())=={1}
table(reports/'reward-once.csv',['Язык','Уровень','Три ID','Засчитано ответов','Баллов','Минут после первой попытки','Минут после повторного завершения','Без дубля'],
    [[x["lang"],x["level"],x["ids"],x["answers"],x["points"],x["minutes"],x["minutes"],'Да'] for x in rewards])
azkar=rows(replay_path("azkar.tsv"))
assert len(azkar)==144
groups=collections.defaultdict(list)
for r in azkar:
    assert int(r['count'])==int(r['target'])>0 and r['arabic'].strip() and r['ref'].strip() and r['url'].startswith('https://')
    groups[r["lang"],r["period"]].append(r)
assert len(groups)==16 and len({r['id'] for r in azkar})==12
for group in groups.values():
    assert len(group)==9 and len(set(x['id'] for x in group))==9 and sum(int(x['count']) for x in group)==118
table(reports/'azkar.csv',['Период','Позиция','ID','Язык','Название','Арабский текст','Смысл','Повторов в приложении','Пройдено','Число указано в передаче','Доказательство','Ссылка'],
    [['Утро' if r['period']=='morning' else 'Вечер',r['position'],r['id'],r['lang'],r['title'],r['arabic'],r['meaning'],r['target'],r['count'],'Да' if r['prescribed']=='true' else 'Нет',r['ref'],r['url']] for r in azkar])
print("KOTLIN",len(jvm),len(rewards),"position",dict(position),"azkar",len(azkar))
status={i:("Исправлен и перепроверен" if i in diff else "Подтверждён") for i in allids}
ru_rows=[]; details=[]; compact=[]; loc_stats=[]
for lang in langkeys:
    s=sum(bool(changed_by[i].get(lang)) for i in allids)
    missing57=sum(not url(x) for x in old[lang].values())
    ref57=sum(not ref(x) for x in old[lang].values())
    assert missing57==83 and ref57==51 and all(ref(x) or not url(x) for x in old[lang].values())
    loc_stats.append([lang,names[lang],len(allids),s,missing57,0,ref57,0,active[lang],len(targets),2*len(targets),6,ui_url(lang)])
table(reports/'languages.csv',['Язык','Название','ID','Изменено локализаций','Без веб-ссылки в 57','Без веб-ссылки в 58','Без библиографической записи в 57','Без записи в 58','Выборов на JVM','ID на Android','Попыток на Android','Сценариев на Android','Архив экранов'],loc_stats)
def displayed(q):
    return [q['q'],q.get('arabic',''),*q['options'],q['answer']+1,correct(q),q['info'],ref(q),url(q)]
def compact_q(q):
    return [q['q'],q.get('arabic',''),q['options'],q['answer'],q['info'],ref(q),url(q)]
for i in allids:
    q=new['ru'][i]
    langs_changed=', '.join(changed_by[i])
    typ='Только источник' if i in citation_only else ('Содержание' if i in diff else 'Без изменений')
    if i in diff and 'ru' not in changed_by[i]:ru_change='Только в переводах'
    else:ru_change=changed_by[i].get('ru','Без изменений')
    ui_summary='8 языков, 16 попыток' if i in diff else 'Отдельной проверки ID на экране нет'
    ru_rows.append([i,status[i],typ,ru_change,langs_changed,categories['ru'][q['cat']],q['difficulty'],
                  old['ru'][i]['q'],q['q'],correct(old['ru'][i]),correct(q),old['ru'][i]['info'],q['info'],ref(old['ru'][i]),url(old['ru'][i]),ref(q),url(q),32,ui_summary])
    tr={}
    for lang in langkeys:
        a,b=old[lang][i],new[lang][i]
        desc=changed_by[i].get(lang,'')
        entry={'b':compact_q(b)}
        if desc:entry.update(a=compact_q(a),d=desc)
        tag='Исправление' if desc else 'Без изменения'
        if i in diff:entry['u']=ui_in[lang,i]
        tr[lang]=entry
        details.append([i,lang,status[i],tag,desc,b['cat'],b['difficulty'],b['contentVersion'],*displayed(a),*displayed(b),4,2 if i in diff else 0])
    compact.append(dict(i=i,l=q['difficulty'],c=q['cat'],t=tr,x=i in diff,s=i in citation_only,m=langs_changed))
head=['Вопрос','Арабский фрагмент','Вариант 1','Вариант 2','Вариант 3','Вариант 4','Номер верного варианта','Текст верного варианта','Пояснение','Ссылка на издание','Веб-ссылка']
table(reports/'questions-ru.csv',['ID','Статус ID','Вид правки по 8 языкам','Что менялось в русском тексте','Изменены языки','Тема','Уровень','Вопрос 57','Вопрос 58','Ответ 57','Ответ 58','Пояснение 57','Пояснение 58','Источник 57','Веб-ссылка 57','Источник 58','Веб-ссылка 58','Проверок на JVM','Проверок на экране'],ru_rows)
table(reports/'translations.csv',['ID','Язык','Статус ID','Локализация','Изменённые поля','Тема','Уровень','Версия материала']+[h+' '+v for v in ('57','58') for h in head]+['Проверок JVM','Попыток на Android'],details)
bundle=dict(b=compact,l=names,c=categories["ru"],u={k:ui_url(k) for k in langkeys},az=azkar)
html=read(root/'report.html').replace('@@DATA@@',json.dumps(bundle,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026'))
(OUT/'ZikrTime-58-Questions.html').write_text(html,encoding="utf-8")
totals={"ids":450,"translations":len(details),"verified":450-len(diff),"changed_ids":len(diff),"citation_only":len(citation_only),
        "body_or_options_or_explanation":len(diff)-len(citation_only),"changed_localizations":sum(map(len,changed_by.values())),
        "edited_fields":{k:sum(a[k]!=b[k] for l in langkeys for i in allids for a,b in [(old[l][i],new[l][i])]) for k in ("q","options","info")},
        "unique_target_urls":123,"russian_chapter_links_per_language":394,"without_url_57":sum(s[4] for s in loc_stats),"without_url_58":0,
        "without_reference_57":sum(s[6] for s in loc_stats),"without_reference_58":0,
        "choices":len(jvm),"correct_choice_position_in_replay":dict(position),
        "reward_rounds":len(rewards),"ui_ids":len(targets),"ui_locale_id_pairs":len(ui_in),"ui_attempts":len(ui_data),
        "ui_rounds":len(flow_rows),"android_ru_jpg":len(list(dest.glob("*.jpg"))),"azkar_unique":12,"azkar_by_period":18,"azkar_localized":len(azkar),
        "original_jpg_total":len(screen_rows),"unique_jpg_digests":2408,"groups_with_same_digest":len(dupes),"groups_across_distinct_ids":different_ids,"groups_across_distinct_langs":different_languages,
        "observed_utc":datetime.now(timezone.utc).isoformat()}
(reports/'summary.json').write_text(json.dumps(totals,ensure_ascii=False,indent=2),encoding='utf-8')
for name in ('OfflineRegisterTest.kt','assemble.py','quiz-ids.json','report.html','check.py'):
    (OUT/'tools').mkdir(exist_ok=True)
    shutil.copyfile(root/name,OUT/'tools'/name)
for name in ('choices.tsv','rewards.tsv','azkar.tsv'):
    (OUT/'protocols'/'jvm').mkdir(exist_ok=True,parents=True)
    shutil.copyfile(replay_path(name),OUT/'protocols'/'jvm'/name)
for f in (evidence/'jvm').rglob('TEST-*.xml'):
    if 'Quiz' in f.name or 'Learning' in f.name or 'OfflineRegister' in f.name or 'Azkar' in f.name:
        (OUT/'junit').mkdir(exist_ok=True)
        shutil.copyfile(f,OUT/'junit'/f.name)
for f in list(others.glob('*.csv'))+list((ru/'quizproof').glob('*.tsv'))+[others/'totals.json',ru/'instrument.txt',ru/'sha256.txt']:
    (OUT/'protocols').mkdir(exist_ok=True)
    shutil.copyfile(f,OUT/'protocols'/f.name)
shutil.copy2(root/'README.md',OUT/'README.md')
manifest="\n".join(f"{sha(p)}  {p.relative_to(OUT).as_posix()}" for p in sorted(OUT.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt')+"\n"
(OUT/'SHA256SUMS.txt').write_text(manifest,encoding='utf-8')
print("VERIFIED",json.dumps(totals,ensure_ascii=False))
