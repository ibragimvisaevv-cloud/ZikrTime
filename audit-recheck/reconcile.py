from report_tools import *
items=rows(full/'data/screens.csv')
assert len(items)==2424
oldhashes=collections.Counter()
original={}
for x in items:
    key=(x['Язык'],x['ID'],x['Этап'])
    assert key not in original
    path=Path(x['Расположение'])
    assert path.parent==Path('screens')/x['Язык']
    assert sha(full/path)==x['SHA-256']
    original[key]=x
    oldhashes[x['SHA-256']]+=1
assert len(oldhashes)==2408
repeat_set={(k,i) for (k,i,slot),v in original.items() if oldhashes[v['SHA-256']]>1}
assert len(repeat_set)==26 and repeat_set=={(k,i) for k in targets for i in targets[k]}
assert sum(oldhashes[v['SHA-256']]>1 and slot!='Вопрос' for (_,_,slot),v in original.items())==0
names={'ru':'Русский','az':'Азербайджанский','en':'Английский','ky':'Кыргызский','kk':'Казахский'}
current=collections.defaultdict(dict)
photo_paths={}
attempts=[]; index=[]; protocols=[]; cards=[]
fresh=set(); areas=set(); apk_set=set()
for k in names:
    path=Path('proof')/k
    raw=path/'quizproof'
    qfile=bank/(k+'.json')
    assert sha(qfile)==sha(full/'sources'/'58'/(k+'.json'))
    questions={q['id']:q for q in load(qfile)['questions']}
    assert len(questions)==450
    for stage in ('preinstall','prelaunch','after'):
        f=path/('route-proof-'+stage+'.txt')
        state=read(f)
        assert "uid=0" in state and re.search(r'(?m)^enabled\s*$',state) and re.search(r'(?mi)^Active default network:\s*none\s*$',state)
        assert re.search(r'(?m)^eth0\s+DOWN',state) and 'IP -4' in state and 'IP -6' in state
        assert not re.search(r'(?m)^\s*(default|0\.0\.0\.0/0|::/0)( |$)',state)
        copy(f,extra/'protocols'/k/f.name)
        for v in ('4','6'):
            f=path/('routes-'+stage+'-'+v+'.txt')
            assert not re.search(r'(?m)^\s*(default|0\.0\.0\.0/0|::/0)( |$)',read(f))
            copy(f,extra/'protocols'/k/f.name)
    manifests=list(path.glob("*.apk.txt"))
    assert len(manifests)==2 and all('android.permission.INTERNET' not in read(m) and m.stat().st_size>0 for m in manifests)
    assert re.search(r'OK \(1 tests?\)',read(path/'instrument.txt'))
    assert not re.search(r'FATAL EXCEPTION|Fatal signal',read(path/'crash.log'))
    for f in manifests+[path/'sha256.txt',path/'instrument.txt',raw/'items.tsv',raw/'info.tsv',raw/'frames.tsv']:
        copy(f,extra/'protocols'/k/f.name)
    apk_set.add(read(path/'sha256.txt'))
    runs=rows(raw/'items.tsv')
    frames=rows(raw/'frames.tsv')
    assert len(runs)==2*len(frames)==len(targets[k])*2
    assert {q['id'] for q in frames}==set(targets[k])
    assert len(list(raw.glob('*-prompt.jpg')))==len(frames)
    for x in frames:
        i=x['id']
        q=questions[i]
        assert x['lang']==k and x['status']=='PASS'
        area=tuple(int(x[key]) for key in ('x','y','width','height'))
        left,top,w,h=area
        assert int(x['screenWidth'])==1080 and int(x['screenHeight'])==2340
        assert 0<=left<left+w<=1080 and 0<=top<top+h<=2340
        assert w>16 and h>10 and int(x['frame'])>=2 and int(x['greenContrast'])>20
        assert re.fullmatch('[a-f0-9]{64}',x['regionSHA256']) and x['regionSHA256'] not in areas
        areas.add(x['regionSHA256'])
        old=original[k,i,'Вопрос']
        oldpath=Path(old['Расположение'])
        src=raw/(i+'-prompt.jpg')
        newsha=sha(src)
        assert src.read_bytes().startswith(b'\xff\xd8\xff')
        assert x['fileSHA256']==newsha and newsha not in oldhashes and newsha not in fresh
        fresh.add(newsha)
        relative=Path('new')/k/src.name
        baseline=Path('before')/k/src.name
        copy(src,extra/relative)
        copy(full/oldpath,extra/baseline)
        assert sha(extra/relative)==newsha and sha(extra/baseline)==old['SHA-256']
        photo_paths[k,i]='repeat/'+relative.as_posix()
        current[k][i]=[newsha,old['SHA-256']]
        choices=[]
        for point in (1,0):
            r,=[r for r in runs if r['id']==i and r['expectedPoint']==str(point)]
            assert r["status"]==r["finish"]==r["doubleTap"]=="PASS" and not r['error'] and r['lang']==k
            assert r["pointsDelta"]==str(point) and r["answersDelta"]=='1' and r["minutesDelta"]=="0"
            if point:assert r["recreate"]=="PASS"
            order=r['order']
            pos=int(r['slot']); canonical=int(r['canonical'])
            assert sorted(order)==list("0123") and int(order[pos])==canonical
            assert int(canonical==q["answer"])==point
            assert r['reference']==q['source']['reference'] and int(r['infoChars'])==len(q['info'].encode('utf-16-le'))//2
            assert r['topic']==q['cat'] and int(r['level'])==q['difficulty']
            shown=' '.join(str(int(v)+1) for v in order)
            choices.append([pos+1,canonical+1,shown])
            attempts.append([i,k,'Верный' if point else 'Неверный',shown,pos+1,canonical+1,q['options'][canonical],point,r['pointsDelta'],1,0,'Зачтено один раз','Пройдено' if point else 'Не проверялось',r['reference']])
        alternatives=[q['options'][int(v)-1] for v in choices[0][2].split()]
        index.append([k,i,q['q'],q['options'][q['answer']],baseline.as_posix(),old['SHA-256'],relative.as_posix(),newsha,x['regionSHA256'],*area,x['frame'],'Да','Да',q['source']['url']])
        cards.append((k,i,q,relative.as_posix(),baseline.as_posix(),newsha,old['SHA-256'],alternatives,choices[0][0]))
        print('VERIFIED_PROMPT',k,i,'stable frame',x['frame'],'old',old['SHA-256'][:12],'fresh',newsha[:12])
    protocols.append([k,len(frames),len(runs),'Нет','Нет','Нет','Нет','Нет',sha(qfile)])
assert len(apk_set)==1
assert len(index)==len(areas)==len(fresh)==26 and len(attempts)==52
selected=[]; after=set()
for x in items:
    k=x['Язык']; i=x['ID']; slot=x['Этап']
    changed=(k,i) in repeat_set and slot=='Вопрос'
    url=photo_paths[k,i] if changed else x['Расположение']
    checksum=current[k][i][0] if changed else x['SHA-256']
    after.add(checksum)
    selected.append([i,k,slot,'Повторный' if changed else 'Первичный',url,checksum,x['Расположение'],x['SHA-256']])
assert len(after)==len(selected)==2424
print("RESULTS 26 new prompts, 52 UI attempts, 2424 distinct selected screenshots, 2450 original and new files retained")
table(extra/'index.csv',['Язык','ID','Вопрос','Верный ответ','Первый файл','SHA-256 первого файла','Повторный файл','SHA-256 повторного файла','SHA-256 области вопроса','X','Y','Ширина','Высота','Стабильный кадр','Текст совпал','Оба выбора проверены','Ссылка'],index)
table(extra/'attempts.csv',['ID','Язык','Тип','Порядок вариантов','Кнопка','Вариант','Выбранный текст','Ожидалось баллов','Начислено баллов','Добавлено ответов','Добавлено минут','Двойное нажатие','Пересоздание экрана','Источник'],attempts)
table(extra/'isolation.csv',['Язык','Снимков','Ответов','INTERNET приложения','INTERNET тестов','Маршрут до установки','Маршрут до запуска','Маршрут после теста','SHA-256 банка'],protocols)
table(extra/'selected-2424.csv',['ID','Язык','Этап','Кадр','Путь в полной галерее','SHA-256 кадра','Путь первого файла','SHA-256 первого файла'],selected)
stats=dict(original=2424,original_digests=2408,affected_files=26,duplicate_groups=10,new_android_prompts=26,
           repeat_ui_attempts=52,distinct_current_screens=2424,all_original_and_repeated=2450,
           langs={k:len(v) for k,v in targets.items()},android_api=31,application_assets_changed=False)
put(extra/'summary.json',json.dumps(stats,ensure_ascii=False,indent=2))
for file in list(Path('audit-reshoot').glob('*'))+list(Path('audit-recheck').glob('*'))+[Path('.github/workflows/quiz-reshoot.yml'),Path('.github/workflows/quiz-publish.yml')]:
    if file.is_file():copy(file,extra/'tools'/file.name)
put(extra/'README.md',"""# Повторные снимки 26 вопросов ZikrTime 58

После распаковки откройте Android-26.html. В каждой карточке есть повторный снимок, исходный файл и две контрольные суммы. Все исходные файлы оставлены без изменений. Снимки получены прямо от Android.

В первом наборе из 2 424 снимков обнаружено 10 групп одинаковых файлов. Они затронули 26 кадров вопроса на пяти языках. Это повод повторить съёмку. Первопричина совпадения неизвестна. При повторном прохождении проверены как правильный, так и ошибочный ответ. Для каждого вопроса при первом показе сделана отдельная фотография экрана. Проверялись координаты видимой области текста и сохранение пикселей этой области в двух последовательных кадрах. Исходный текст проверялся в дереве интерфейса Compose. Все 26 повторных JPEG различны.

Устройства Android 12 работали на эмуляторах API 31. Разрешение INTERNET удалено из обоих APK. Перед установкой, перед запуском и после тестов проверены авиарежим и отсутствие сетевого маршрута. Режим теста использует преднастроенные локальные сессии, реальные экраны и обработчики. Приложение и банк вопросов остались без правок. При переходе между двумя снимками положение вариантов может отличаться.

- index.csv сопоставляет первые и повторные файлы и приводит область вопроса в пикселях.
- attempts.csv содержит 52 дополнительных ответа, по одному правильному и ошибочному.
- isolation.csv и protocols содержат контроль конфигурации и полные журналы проверок.
- selected-2424.csv содержит указатель всех кадров в архиве полной галереи. В этом отдельном пакете есть только затронутые 26 пар.
- SHA256SUMS.txt позволяет проверить сохранность всех файлов в текущей папке.

Основной запуск повторной проверки доступен на https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/50552089392 .
Архив исходных снимков доступен на https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/50551287500/artifacts/17334519280 .
""")
def escape(s):
    return html.escape(str(s),quote=True)
def gallery():
    source=read(small/'ZikrTime-58-Questions.html')
    pieces=[source[:source.index('</style>')].replace('<title>ZikrTime · Проверка вопросов и азкаров</title>','<title>ZikrTime · Повторные снимки</title>')]
    pieces.append(""" 
main{max-width:880px}
.aligner{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:18px;align-items:start}
.shot{display:block;width:100%;height:auto;border-radius:12px;border:1px solid var(--rule)}
figure{margin:0}figcaption{display:block;font-weight:600;text-align:left;margin-bottom:8px}
.sha{font:.77rem/1.5 monospace;color:var(--soft);overflow-wrap:anywhere;display:block;margin-top:10px}
nav a,.bar a{display:inline-block;padding:10px 12px;border-radius:9px;background:var(--selected);text-decoration:none;font-weight:600}
.bar{margin:20px auto;display:flex;flex-wrap:wrap;gap:9px}
section>h2{margin-top:32px}
article{margin:18px 0;padding:24px}article h3{margin:13px 0 0;font-size:1.26rem}
article:target {outline:3px solid var(--brand);outline-offset:3px}
li{padding:3px 4px}li.ok{background:var(--selected);font-weight:bold;border-radius:5px}
@media(max-width:600px){.aligner{grid-template-columns:1fr}article{padding:14px}.bar a,nav a{font-size:.92rem}}
</style></head>
<body><header id="top"><div class="inner"><div class="mark"><b>ZikrTime</b><span>Android 12 · Сборка 58</span></div>
<h1>Повторные снимки</h1><p>У 26 вопросов первые кадры совпали с другими файлами. Повторно открыли каждый вопрос и дождались двух одинаковых кадров в области его текста. Все новые снимки различаются.</p>
<div class="stats"><div><strong>26</strong>новых снимков</div><div><strong>5</strong>языков</div><div><strong>52</strong>ответа</div><div><strong>26</strong>первых файлов</div></div></div></header>
<main><nav aria-label="Языки">""")
    for k in names:
        pieces.append(f'<a href="#{k}">{names[k]} · {len(targets[k])}</a>')
    pieces.append("""</nav><div class="bar"><a href="index.csv">Указатель CSV</a><a href="attempts.csv">Результаты</a><a href="isolation.csv">Изоляция сети</a><a href="SHA256SUMS.txt">Контрольные суммы</a></div>
<article><h2>Как читать пары</h2><p>Для проверки используйте новый кадр. Прежний сохранён для сравнения и может содержать другое изображение. Нажмите на снимок, чтобы открыть его в полном размере.</p><p class="tiny">Для проверки вопросов использовались автономные эмуляторы. Выполнены верный и неверный выбор, проверены повторное нажатие и восстановление экрана. Снимок показывает состояние до первого выбора.</p></article>""")
    for k in names:
        pieces.append(f'<section id="{k}"><h2>{names[k]} · {len(targets[k])}</h2>')
        for lang,i,q,relative,baseline,newsha,oldsha,answers,correct in cards:
            if k!=lang:continue
            pieces.append(f'<article id="{k}-{i}"><div class="overline"><span class="badge">{k.upper()} · Оба ответа проверены</span><span>{i}</span></div><h3 lang="{k}" dir="auto">{escape(q["q"])}</h3>')
            if q.get('arabic'):
                pieces.append('<p dir="rtl" lang="ar" class="ar">'+escape(q["arabic"])+'</p>')
            pieces.append('<ol>')
            for n,option in enumerate(answers,1):
                attr=' class="ok"' if n==correct else ''
                marker=' ✓' if n==correct else ''
                pieces.append(f'<li{attr} lang="{k}">{escape(option)}{marker}</li>')
            pieces.append('</ol><div class="aligner">')
            for path,title,digest in [(relative,'Повторный снимок',newsha),(baseline,'Первый файл',oldsha)]:
                pieces.append(f'<figure><figcaption>{title}</figcaption><a href="{path}" target="_blank" rel="noopener"><img class="shot" loading="lazy" src="{path}" alt="{title} · {k} · {i}" width="1080" height="2340"></a><span class="sha">SHA-256 · {digest}</span></figure>')
            pieces.append('</div><p><a href="#top">К выбору языка ↑</a></p></article>')
        pieces.append('</section>')
    pieces.append('<div class="end">ZikrTime · Выборка из 26 повторных снимков</div></main></body></html>')
    return '\n'.join(pieces)
put(extra/'Android-26.html',gallery())
seal(extra)
