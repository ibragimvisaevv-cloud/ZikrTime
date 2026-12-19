"""Independent, read-only recheck of six synthetic Android trace directories."""
import csv, gzip, hashlib, json, os, re, shutil, traceback
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path
from collections import Counter

ROOT=Path("supplement")
ROOT.mkdir(exist_ok=True)
PROFILES={33:230332000,34:230342000,35:230352000}
ROUTES="home knowledge focus more quran azkar quiz prayer_journal prayer_settings city qibla progress reading_reminders guide apps alarm ramadan zakat quiz_cards language".split()
RU=dict(zip(ROUTES,"Главная|Знания|Лимиты|Настройки|Коран|Азкары|Викторина|Дневник намазов|Расписание|Город|Кибла|Прогресс|Напоминания|Справка|Приложения|Будильник|Рамадан|Закят|Карточки|Язык".split("|")))
REV="6017ba2b3522dec588c5fa95df0f91fbbbc47d7a"
RUN=50552024452
APP="com.zikrtime.app"
errors=[]
review=[]
profiles=[]
starts=[]
samples=[]
series=[]
steps=[]
def check(ok,why,soft=False):
    if not ok:(review if soft else errors).append(why)
def read(p):
    return p.read_text(encoding="utf-8-sig",errors="replace")
def save(name,lines):
    cols=list(dict.fromkeys(k for row in lines for k in row))
    with (ROOT/name).open("w",encoding="utf-8-sig",newline="") as f:
        out=csv.DictWriter(f,fieldnames=cols)
        out.writeheader()
        out.writerows(lines)
def verify(version,api,base):
    name=f"{version}/{api}"
    folder=Path("inputs")/name
    dest=ROOT/name
    dest.mkdir(exist_ok=True,parents=True)
    records=[json.loads(line) for line in read(folder/"audit.jsonl").splitlines() if line.strip()]
    summary=next(q for q in records if q["kind"]=="summary")
    profile=next(q for q in records if q["kind"]=="profile")
    bursts=[q for q in records if q["kind"]=="burst"]
    failures=[q for q in records if q["kind"]=="issue"]
    check(not failures and not summary["issues"],f"{name} ошибки исполнения {failures}")
    check(all(q["api"]==api for q in records) and profile["base"]==base,name+" неверный профиль")
    apk=read(folder/"debug.sha256").split()[0]
    for file in ("audit.jsonl","commands.sh","debug.sha256","avd.txt","event-failures.txt","crashes.txt","memory-final.txt","gfx-final.txt","package.txt","tested-source.txt"):
        if (folder/file).is_file():shutil.copy2(folder/file,dest/file)
    gate="проверка активной сети"
    extra=[]
    if version=="final":
        check(read(folder/"tested-source.txt").strip()==REV,name+" другая ревизия")
        installed=next(q for q in records if q["kind"]=="installed-debug")
        check(installed["apk"]==apk,name+" байты после установки изменились")
        gate="до установки, перед каждой серией и в конце"
        for stage in ("initial","last_check","final"):
            for kind in ("net","routes","iptables","ip6tables"):
                file=folder/f"{kind}-{stage}.txt"
                s=read(file)
                shutil.copy2(file,dest/file.name)
                if kind=="net":
                    ok=re.search(r"Active default network:\s*(none|null|no default)",s,re.I)
                elif kind=="routes":
                    ok=not re.search(r"^default .*dev (eth|wlan|rmnet|radio)",s,re.M)
                else:
                    ok=re.search(r"^-P OUTPUT DROP",s,re.M) and re.search(r"^-A OUTPUT ! -o lo -j DROP",s,re.M)
                check(ok,f"{name} контроль {kind} {stage} не пройден")
        def granted(phase):
            text=read(folder/f"permissions-{phase}.txt")
            return set(re.findall(r"^\s+(android\.permission\.[A-Z0-9_]+): granted=true",text,re.M))
        extra=sorted(granted("after")-granted("before"))
        check(not extra, f"{name} появились разрешения {extra}")
    cmd=read(folder/"commands.sh").splitlines()
    points=set()
    counts=Counter()
    routes=Counter()
    stops=Counter()
    ram=[]
    for q in (q for q in records if q["kind"]=="metrics"):
        pss=re.search(r"TOTAL PSS:\s*(\d+)", " ".join(q["mem"]))
        sample=dict(version=version,api=api,elapsed=q["elapsed"],series=q["tag"],pid=q["pid"],pss_kb=int(pss[1])if pss else "",frames=" | ".join(q["frame"]))
        if pss:ram.append(sample["pss_kb"])
        samples.append(sample)
    for b in bursts:
        i=b["i"]
        label=f"{name} серия {i}."
        route=b["route"]
        check(route==ROUTES[i%len(ROUTES)] and b["seed"]==base+i,label+" Порядок серий изменён")
        check(f"# route={route} seed={base+i}" in cmd,label+" Нет маршрута")
        check(any(f"-e seed {base+i} -e count "in line for line in cmd),label+" Нет команды")
        xml=folder/f"{i:03d}-{route}.xml"
        owner=next(ET.fromstring(xml.read_bytes()).iter("node")).get("package")
        check(owner==APP,label+" Другое окно "+str(owner))
        if version=="final":
            (dest/"entry").mkdir(exist_ok=True)
            shutil.copy2(xml,dest/"entry"/xml.name)
        path=folder/f"gestures-{i:03d}.csv"
        events=list(csv.DictReader(read(path).splitlines()))
        kinds=Counter(r["kind"] for r in events)
        check(len(events)==b["gestures"]==b["foreground"]==b["taps"]+b["swipes"] and kinds["tap"]==b["taps"] and kinds["swipe"]==b["swipes"],label+" Ошибка счётчиков")
        check(kinds["tap"]*2+kinds["swipe"]*6==b["input_events"],label+" Ошибка подсчёта MotionEvent")
        elapsed=0
        xy=set()
        trees=set()
        for step,e in enumerate(events,1):
            t=int(e["elapsed_ms"])
            x,y,x2,y2=[int(e[k]) for k in ("x","y","x2","y2")]
            check(t>=elapsed and step==int(e["step"]),label+f" Шаг {step} нарушает хронологию")
            check(e["window"]!="" and int(e["labels"])>0 and int(e["nodes"])>=5,label+f" Шаг {step} без окна или элементов")
            check(x==x2 and (e["kind"]!="tap" or y==y2),label+f" Шаг {step} с ошибочными координатами")
            elapsed=t
            xy.add((x,y))
            trees.add(e["snapshot_hash"])
            if version=="final":
                steps.append(dict(api=api,series=i,route_at_start=route,seed=b["seed"],**e))
        check(len(xy)>=min(10,len(events)),label+" Уточнить повторение координат",True)
        points.update(xy)
        routes[route]+=len(events)
        stops[b["reason"]]+=1
        counts.update({"gestures":len(events),"tap":kinds["tap"],"swipe":kinds["swipe"],"foreground":b["foreground"],"sampled":b["sampled"]})
        series.append(dict(version=version,api=api,series=i,seed=b["seed"],route_at_start=route,gestures=len(events),taps=kinds["tap"],swipes=kinds["swipe"],window_checks=b["foreground"],states=b["states"],trace_states=len(trees),unique_points=len(xy),elapsed_ms=elapsed,reason=b["reason"]))
    check(dict(routes)==summary["byroute"],name+" маршруты расходятся")
    check(counts["gestures"]==counts["foreground"]==10000,name+" недостаточно событий")
    check(len(summary["changed"])>=8 and sum(c>=50 for c in routes.values())>=12,name+" мало маршрутов")
    check(len(bursts)==len(list(folder.glob("gestures-*.csv"))),name+" другой набор трасс")
    check((folder/"event-failures.txt").stat().st_size==0,name+" приложение отражено в событиях ошибок")
    spectra=Counter()
    cases=[]
    with gzip.open(folder/"logcat.txt.gz","rt",encoding="utf-8",errors="replace") as log:
        for line in log:
            if "com.zikrtime.app" in line and re.search(r"am_anr|am_crash|ANR in com\.zikrtime\.app|Process: com\.zikrtime\.app[, ]|>>> com\.zikrtime\.app <<<|Fatal signal",line):
                cases.append(line[:380])
            for term in ["OutOfMemoryError","TransactionTooLargeException","FATAL EXCEPTION","ANR in ","Fatal signal","Skipped "]:
                if term in line:spectra[term]+=1
    check(not cases,name+" проверка logcat "+repr(cases[:4]))
    check(not any(val for k,val in spectra.items() if k!="Skipped "),name+" общесистемные маркеры для разбора "+str(spectra),True)
    for route in ROUTES:
        changed=route in summary["changed"]
        starts.append(dict(version=version,api=api,route=route,name_ru=RU[route],gestures=routes[route],sampled_change=changed))
    stats=dict(version=version,api=api,base=base,profile=profile["font"],seconds=summary["elapsed"],series=len(bursts),**counts,points=len(points),starts=sum(v>0 for v in routes.values()),changed=len(summary["changed"]),stops=dict(stops),pss_min=min(ram,default=None),pss_max=max(ram,default=None),pss_samples=len(ram),app_markers=len(cases),system_counts=dict(spectra),extra_grants=extra,connectivity=gate,apk=apk)
    print("CHECK",json.dumps(stats,ensure_ascii=False),flush=True)
    return stats

for version in ("first","final"):
    for api,base in PROFILES.items():
        try:profiles.append(verify(version,api,base))
        except Exception as e:
            traceback.print_exc()
            errors.append(f"{version}/{api} нет полного результата {e!r}")
checks=[x for x in profiles if x["version"]=="final"]
check(len(checks)==3 and len(set(x["apk"] for x in checks))==1,"Нужен один APK на всех трёх профилях")
check(len(steps)==30000,"Ожидалось 30 000 финальных событий, найдено "+str(len(steps)))
for filename,rows in [("profiles.csv",profiles),("starts.csv",starts),("series.csv",series),("events.csv",steps),("samples.csv",samples)]:
    save(filename,rows)
report=dict(source=REV,run=RUN,first_run=50536507563,final_events=len(steps),problems=errors,review=review,profiles=profiles)
(ROOT/"summary.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
print("REPORT",json.dumps({k:v for k,v in report.items() if k!="profiles"},ensure_ascii=False))
def el(t):return escape(str(t))
def table(header, rows):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+el(k)+'</th>' for k in header)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+el(v)+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def n(i):return f'{i:,}'.replace(',',' ')
def rows_summary(items):
    for x in sorted(items,key=lambda i:(i["api"],0 if i['version']=="first" else 1)):
        yield ['Итоговая' if x["version"]=="final" else 'Первая',x['api'],x['profile'],x['base'],x['series'],n(x['gestures']),n(x['tap']),n(x['swipe']),n(x['points']),n(x['foreground']),x['changed'],x['app_markers'],f'{x["seconds"]/60:.1f}']
def route_stats():
    for k in ROUTES:
        r=[x for x in starts if x['route']==k and x['version']=='final']
        yield [RU[k],k]+[next((x['gestures'] for x in r if x['api']==a),'—') for a in PROFILES]+[sum(x['gestures'] for x in r),sum(x['sampled_change'] for x in r)]
def reasons():
    codes=sorted(set(k for x in profiles for k in x['stops']))
    for k in codes:
        yield [k]+[next((x['stops'].get(k,0) for x in checks if x['api']==a),'—') for a in PROFILES]+[sum(x["stops"].get(k,0) for x in checks)]
def card(value,text):
    return f'<div><b>{el(value)}</b><span>{el(text)}</span></div>'
def trace(issue_list,css):
    return '' if not issue_list else '<section class="'+css+'"><ul>'+''.join('<li>'+el(q)+'</li>'for q in issue_list)+'</ul></section>'
head="""<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ZikrTime · Случайные жесты</title><style>
:root{--surface:#fff;--text:#102f2e;--muted:#46635e;--paper:#edf5f2;--line:#c9ded8;--accent:#116b5e;--warn:#794500;--err:#ac2632}
@media(prefers-color-scheme:dark){:root{--surface:#132b29;--text:#edf5f2;--muted:#bccdc7;--paper:#0e1e1b;--line:#315149;--accent:#81e7cd;--warn:#ffd992;--err:#ff969e}}
*{box-sizing:border-box}body{margin:0 auto;background:var(--paper);color:var(--text);font:16px/1.53 system-ui,sans-serif;max-width:1280px;padding:24px clamp(10px,4vw,36px)}article,section{padding:clamp(16px,3vw,30px);margin:18px 0;background:var(--surface);border:1px solid var(--line);border-radius:16px}
h1,h2{line-height:1.15;letter-spacing:-.02em;margin:.2em 0 .55em}h1{font-size:clamp(26px,4vw,44px)}p{max-width:78ch;margin:.5em 0 1em;color:var(--muted)}
a{color:var(--accent);text-underline-offset:.2em}a:focus-visible{outline:2px solid currentColor}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));gap:10px;margin:1.3em 0}
.cards div{background:var(--paper);padding:16px;border-radius:12px}.cards b,.cards span{display:block}.cards b{font-size:clamp(23px,3vw,32px);line-height:1.25;color:var(--accent)}.cards span{font-size:14px;color:var(--muted)}code,li{overflow-wrap:anywhere}code{font:13px ui-monospace,monospace}
.scroll{overflow:auto}table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%;font-size:14px}th,td{text-align:right;padding:8px;white-space:nowrap;border-bottom:1px solid var(--line)}th{background:var(--paper);color:var(--muted)}td:first-child,th:first-child{text-align:left}tr:hover td{background:var(--paper)}.fail{color:var(--err)}.warn{color:var(--warn)}
</style><main><article><small>ZikrTime · Android 0.8.28 · 58 debug</small><h1>Проверка случайными жестами</h1>
<p>Три одноразовых эмулятора с синтетическими настройками. Учитывается каждое нажатие или движение пальца целиком. Системные команды возврата и отдельные события касания в сумму не входят.</p>"""
html=head+'<div class="cards">'+''.join(card(n(sum(x[k] for x in checks)),title) for k,title in [('gestures','жестов в итоговой версии'),('tap','нажатий'),('swipe','свайпов'),('foreground','проверок окна перед жестами'),('app_markers','маркеров аварий в журнале приложения')])+'</div>'
html+='<p><b>'+('Нужен разбор' if errors else 'Сверка трасс пройдена')+'</b>. Файлы этой выборки можно открыть без интернета.</p>'
html+=f'<p>Исходники приложения <code>{el(REV)}</code><br>SHA-256 установленного debug APK <code>{el(checks[0]["apk"] if checks else "нет данных")}</code></p>'
html+=f'<a href="https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/{RUN}">Итоговый прогон</a> · <a href="https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/50536507563">Первый прогон</a> · <a href="events.csv">Трасса</a> · <a href="series.csv">Серии</a> · <a href="summary.json">Результаты сверки</a></article>'
html+=trace(errors,'fail')+trace(review,'warn')
html+='<section><h2>Проверка ввода не пройдена</h2><p>Android передал как минимум два нажатия странице системных настроек уведомлений. Профили Android 14 и 15 получили право на уведомления. Проверка окна перед вводом опиралась на устаревшее дерево. Точное число нажатий внутри приложения установить нельзя. Данные и права остальных устройств пользователя не затронуты.</p><a href="README.md">Хронология и проверка прав</a></section>'
html+='<section><h2>Профили устройств</h2><p>Оба прогона использовали отладочные варианты сборки 58 с разным кодом. Сравнение времени зависит от нагрузки виртуальных машин. Длительности параллельных задач не суммируются.</p>'
html+=table(['Версия','API','Шрифт','Базовый seed','Серии','Жесты','Нажатия','Свайпы','Точки','Окна','Изменения*','Ошибки**','Минуты'],rows_summary(profiles))
html+='<p>* Число точек входа с несколькими состояниями дерева хотя бы в одной серии. При проверке учитывается и изменение часов. ** Строки logcat с аварией или ANR и именем процесса ZikrTime.</p></section>'
html+='<section><h2>С какой страницы начиналась серия</h2><p>При открытии раздела сохранялась структура интерфейса. В ходе серии возможны переходы на дочерние страницы. Первая колонка определяет точку входа. Последняя показывает, на скольких профилях менялось дерево элементов.</p>'
html+=table(['Раздел','Маршрут','API 33','API 34','API 35','Всего','Изменения'],route_stats())+'</section>'
html+='<section><h2>Остановки серий</h2><p>Каждая серия получает до 200 жестов. После смены активного окна серия останавливается. Например, появление экранной клавиатуры заканчивает серию, затем проверка продолжается с новой точки входа.</p>'
html+=table(['Причина','API 33','API 34','API 35','Всего'],reasons())
html+='<p>complete означает выполнение квоты. static означает отсутствие второго состояния после 100 жестов. window-* означает передачу фокуса другому окну. store-excluded означает, что проверка заметила раздел магазина и прервала серию.</p></section>'
html+='<section><h2>Границы проверки</h2><p>Итоговый прогон проверяет отсутствие активной сети и исходящий фильтр IPv4 и IPv6 до установки, перед сериями и после завершения. В первом прогоне был менее строгий контроль сетевого состояния. Выводы об изоляции итогового прогона к нему не переносятся.</p><p>Открытие исходной страницы выполняется через диагностический параметр. Перед каждым жестом читалась принадлежность текущего окна. На Android 14 и 15 возникло новое разрешение на уведомления. В обеих сериях Android зарегистрировал нажатие в системных настройках уведомлений. Проверка ограничения ввода окном приложения не пройдена. В README.md приведены времена, координаты и номера серий. В папках final/34 и final/35 находятся журналы permission-transition.log. Это не гарантирует, что каждое касание меняло состояние или что проверены все кнопки. Отдельно нужны направленные сценарии.</p><p>Замеры памяти сделаны в начале части серий после перезапуска процесса. Они не измеряют утечку памяти при непрерывной работе. Виртуальный GPU и debug-режим влияют на длительность кадров. Производительность реального смартфона не измерялась.</p></section></main></html>'
(ROOT/"index.html").write_text(html,encoding="utf-8")
assert not errors,errors[:6]
