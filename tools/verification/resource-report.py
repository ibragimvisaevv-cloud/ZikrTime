"""Assemble an offline, immutable image register from an application checkout and isolated tests.
Only read raster image dimensions and verify decoding. Never create or retouch screenshots.
"""
from pathlib import Path
from collections import Counter, defaultdict
from html import escape
import json, csv, hashlib, subprocess, shutil, re, sys, os, xml.etree.ElementTree as ET
from PIL import Image

ROOT=Path("package")
LIVE=Path("app/src/main")
REPORT=Path("audit-dec/results/assetreview")
BASE="6017ba2b3522dec588c5fa95df0f91fbbbc47d7a"
PROBE="50553963820"
PLACEMENT="50554234587"
SPECS=json.loads(Path("tools/verification/resource-inputs.json").read_text())
SUPPLEMENT=json.loads(Path("tools/verification/resource-reviews.json").read_text())
EDIT=json.loads(Path("tools/verification/resource-updates.json").read_text())
FILEMAP={path:(int(size),sha) for path,size,sha in SPECS}
assert len(FILEMAP)==104
assert sum(f.endswith(".xml") for f in FILEMAP)==58
assert len(SUPPLEMENT)==29
assert len([p for p in FILEMAP if p.endswith((".webp",".jpg"))])==46
assert all(p.startswith("app/src/main/") for p in FILEMAP)
actual={p.as_posix() for p in LIVE.rglob("*") if p.is_file() and (p.suffix.lower() in {".png",".jpg",".webp",".avif",".gif",".svg",".jpeg"} or p.suffix==".xml" and any(tok in p.as_posix() for tok in ("/drawable","/mipmap")))}
assert actual==FILEMAP.keys(), sorted(actual ^ FILEMAP.keys())
def read_rows(p,delimiter=","):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter=delimiter))
def save_rows(p, rows, columns):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f, fieldnames=columns, extrasaction="ignore", quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(rows)
def dimensions(p):
    with Image.open(p) as im:
        im.load()
        return im.size
old={x["source_path"]:x for x in read_rows(ROOT/REPORT/"asset-images.csv")}
assert len(old)==75
assert set(old).isdisjoint(SUPPLEMENT)
assert set(old).union(SUPPLEMENT)==set(FILEMAP)
assert all((ROOT/s).read_bytes()==Path(s).read_bytes() for s in old)
for src in SUPPLEMENT:
    (ROOT/src).parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src, ROOT/src)
for path in ("light.tsv","dark.tsv","net-default.txt"):
    shutil.copyfile(Path("evidence104")/path, ROOT/"evidence104"/path)
native={}
for name in ["light.tsv","dark.tsv"]:
    for entry in read_rows(ROOT/"evidence104"/name,"\t"):
        p=ROOT/"evidence104"/entry["file"]
        assert int(entry["visible"])>0
        assert dimensions(p)==(int(entry["width"]),int(entry["height"]))
        if entry["kind"]=="xml":
            k=entry["source"]
            assert k not in native
            if "-night/" in k: assert "-night" in entry["resolved"],entry
            native[k]=entry
assert len(native)==19
with (ROOT/"evidence/after/native.csv").open(newline="") as f:
    iconrows = list(csv.reader(f))
assert len(iconrows)==39
icons={v[0]:(idx,*v[1:]) for idx,v in enumerate(iconrows)}
refs=defaultdict(set)
names={Path(k).stem for k in FILEMAP}
pattern=re.compile(r'(?:R\.(?:drawable|mipmap)\.|@(?:drawable|mipmap)/)([a-zA-Z0-9_]+)')
for p in sorted(LIVE.rglob("*")):
    if p.suffix not in {".kt",".xml",".java",".json",".html",".js",".css"}:continue
    short=p.relative_to(LIVE).as_posix().removeprefix("java/com/zikrtime/app/")
    if p.suffix==".json" and "assets/guide" not in p.as_posix():continue
    for i,line in enumerate(p.read_text(encoding="utf-8-sig",errors="replace").splitlines(),1):
        for name in pattern.findall(line):
            if name in names:refs[name].add(short+":"+str(i))
        for name in re.findall(r'([A-Za-z0-9_-]+)\.(?:webp|jpg|png)\b',line):
            if name in names:refs[name].add(short+":"+str(i))
def links(*parts): return " | ".join(x for x in parts if x)
rows=[]
for path,(size,sha) in sorted(FILEMAP.items()):
    p=Path(path)
    name=p.stem
    rid=p.relative_to(LIVE).as_posix()
    data=p.read_bytes()
    assert len(data)==size and hashlib.sha256(data).hexdigest()==sha
    blob=subprocess.check_output(["git","hash-object",path],text=True).strip()
    xml=p.suffix==".xml"
    origin="75" if path in old else "104"
    if path in old:
        row=old[path].copy()
        assert row["git_blob_sha1"]==blob, path
        assert int(row["bytes_after"])==size,path
        row.update(EDIT.get(name,{}))
        if "coverage" not in row:
            row["coverage"]="screen" if row["status_ru"] in {"Показан","Оставлен и показан","Обновлён и показан"} else ("no-use" if name=="stone_bead" else "hidden" if name=="ic_telegram" else "render")
        row["from_run"]=row.get("from_run") or "50551470003"
    else:
        row=SUPPLEMENT[path].copy()
        row["from_run"]=row.get("from_run") or PROBE
    source_path=p.as_posix()
    if xml:
        ET.parse(p)
        if path in old:
            idx,w,h,visible,typ=icons[name]
            w,h=map(int,(w,h))
            assert int(visible)>0
            assert (w,h)==(int(row["width_px"]),int(row["height_px"]))
            dpi=480
            typ=typ.strip()
        else:
            entry=native[rid]
            idx=None
            w,h,visible=int(entry["width"]),int(entry["height"]),entry["visible"]
            typ=ET.parse(p).getroot().tag
            dpi=420
            row["native_detail_path"]="evidence104/"+entry["file"]
            row["resolved_xml_path"]=entry["resolved"]
        batch="VECTOR"
        basis="Растеризация Android"
    else:
        w,h=dimensions(p)
        if path in old:assert (w,h)==(int(row["width_px"]),int(row["height_px"]))
        row["native_detail_path"]=source_path
        typ=p.suffix.upper().lstrip(".")
        dpi=visible=""
        idx=None
        batch="SCENE" if any(x in rid.lower() for x in ("horizon","mosque","tasbih","scenic","scene","sky","landscape","medina","mecca")) else "OTHER"
        basis="Размер исходника"
    if rid.startswith("assets/guide/"): section="Руководство"
    elif name.startswith("widget_"):section="Виджеты"
    elif batch=="SCENE":section="Сцены"
    elif xml:section="Значки"
    else:section="Иллюстрации"
    references=" | ".join(sorted(refs[name]))
    row.update(ID=rid,resource=name,batch=batch,bytes=size,section_ru=section,source_path=path,
               width_px=w,height_px=h,bytes_after=size,argb_estimate_bytes=w*h*4,dimension_basis_ru=basis,render_dpi=dpi,
               visible_px=visible,format=typ,sha256=sha,git_blob_sha1=blob,icon_index=idx,
               code_reference=row.get("code_reference") or references)
    row["Статические ссылки"]=references
    row["confirmed"]=int(row["coverage"] in {"screen","remote"})
    row["coverage_ru"]={"screen":"Экран Android","remote":"Макет RemoteViews","no-use":"Нет активного места","hidden":"Скрыт в интерфейсе","render":"Только рендер","uncertain":"Не подтверждено"}[row["coverage"]]
    if row["confirmed"]: assert row.get("usage_frame_path"), name
    assert row["review_ru"] and row["title_ru"]
    for key in ["native_detail_path","usage_frame_path","previous_frame_path","secondary_frame_path","launcher_frame_path"]:
        file=row.get(key)
        if file:
            assert not Path(file).is_absolute() and ".." not in Path(file).parts
            assert (ROOT/file).is_file(), (name,key,file)
    if row.get("previous_frame_path"):
        assert dimensions(ROOT/row["usage_frame_path"])==dimensions(ROOT/row["previous_frame_path"]),name
    rows.append(row)
assert len(rows)==len(set(r["ID"] for r in rows))==104
assert Counter(r["batch"] for r in rows)=={"VECTOR":58,"OTHER":36,"SCENE":10}
assert sum(bool(r.get("previous_frame_path")) for r in rows)==30
columns=["ID","batch","bytes","resource","Статические ссылки","section_ru","title_ru","coverage_ru","confirmed","status_ru","review_ru","source_path","native_detail_path","usage_frame_path","previous_frame_path","secondary_frame_path","launcher_frame_path","from_run","code_reference","target_ltrb_0_1","width_px","height_px","dimension_basis_ru","render_dpi","argb_estimate_bytes","visible_px","format","resolved_xml_path","bytes_before","bytes_after","git_blob_sha1","sha256"]
save_rows(ROOT/REPORT/"asset-images-104.csv",rows,columns)
shutil.copyfile(ROOT/REPORT/"asset-images-104.csv",ROOT/"asset-images-104.csv")
counts=Counter(r["coverage"] for r in rows)
print("Coverage",counts)
print("Aggregate bytes",sum(r["bytes"] for r in rows))
print("Unconfirmed",[(r["ID"],r["coverage"]) for r in rows if not r["confirmed"]])
print("Sections",Counter(r["section_ru"] for r in rows))


def spaced(n): return f"{n:,}".replace(","," ")
def e(v):return escape(str(v),quote=True)
total=spaced(sum(x["bytes"] for x in rows))
verified=sum(x["confirmed"] for x in rows)
blocked=len(rows)-verified
groups=["Руководство","Иллюстрации","Значки","Сцены","Виджеты"]
unshown=" · ".join(sorted(x["resource"] for x in rows if not x["confirmed"]))
def ref(label,path):
    return '<a rel="noopener" target="_blank" href="'+e(path)+'">'+e(label)+'</a>'
def img(label,path, cls="",index=None):
    if not path:return ""
    inner=f'<img loading="lazy" decoding="async" alt="{e(label)}" src="{e(path)}">'
    if index is not None:
        brand=index>=34
        cx=190+380*(index-34) if brand else 158+316*(index%6)
        cy=1440 if brand else 96+208*(index//6)
        width,height=(372,444) if brand else (300,207)
        # HTML viewBox addresses one cell of the original shared, unmodified Android proof.
        x=max(0,cx-width//2)
        y=cy-180 if brand else cy-96
        inner=f'<svg aria-label="{e(label)}" viewBox="{x} {y} {width} {height}" xmlns="http://www.w3.org/2000/svg"><image href="{e(path)}" width="1900" height="1700"/></svg>'
    return f'<figure class="{cls}"><a title="Открыть файл в полном размере" target="_blank" rel="noopener" href="{e(path)}">{inner}</a><figcaption>{e(label)}</figcaption></figure>'
style=Path("tools/verification/resource-report.css").read_text()
head=f"""<!doctype html>
<html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ZikrTime · Графика Android</title>
<style>{style}</style>
<body><main><header><div class="over">ZikrTime &nbsp; / &nbsp; Android &nbsp; / &nbsp; 6017ba2</div>
<h1>Изображения в приложении</h1>
<p>104 исходных файла занимают {total} байт. У {counts['screen']} есть кадр интерфейса, ещё у {counts['remote']} — результат работы Android RemoteViews. Для {blocked} размещение не подтверждено.</p>
<div class="links">{ref("Таблица CSV","asset-images-104.csv")}{ref("Описание проверки","README.md")}{ref("Контрольные суммы","SHA256SUMS.txt")}</div></header>
<nav aria-label="Разделы">"""+"".join(f'<a href="#g{i}">{name} <span>{sum(x["section_ru"]==name for x in rows)}</span></a>' for i,name in enumerate(groups))+"""<a href="#additional">Ещё 4 пары</a><a href="#external">Сервер</a></nav>
<section class="note"><h2>Как смотреть</h2>
<p>Нажмите на изображение, чтобы открыть его в полном размере. В справке второй и третий столбцы показывают один шаг до и после изменений. Для значков открывается исходный лист Android. У декоративных слоёв прозрачная область может занимать большую часть кадра.</p>
<p>Снимки сделаны на изолированных эмуляторах с тестовыми данными. Для виджетов отдельно указаны отрисовка готового макета и рабочий стол. Снимок рабочего стола иллюстрирует тип виджета. Точный вариант темы определяется в проверке RemoteViews.</p>
<details><summary>Где нет подтверждения на экране</summary><p>"""+e(unshown)+"""</p></details></section>
<div class="tools"><label>Поиск <input type="search" aria-label="Название, путь или результат" id="query" placeholder="Например, лимиты"></label>
<label><input type="checkbox" id="only"> Только без подтверждения</label>
<output id="found">104 из 104</output></div>"""
parts=[head]
for idx,group in enumerate(groups):
    members=[r for r in rows if r["section_ru"]==group]
    if group=="Руководство":
        members.sort(key=lambda r:list(old).index(r["source_path"]))
    parts.append(f'<section class="group" id="g{idx}"><h2>{group} <span>{len(members)}</span></h2>')
    for row in members:
        rid=row["ID"]
        name=row["resource"]
        native=row["native_detail_path"]
        status=row["coverage_ru"]
        source=row["source_path"]
        label="Слой Android" if row["batch"]=="VECTOR" else "Исходник"
        cls="mono" if name.startswith("widget_") or name=="ic_nav_focus" else ""
        media=img(label,native,cls,row["icon_index"])
        before=row.get("previous_frame_path")
        if before:media+=img("До",before)
        legend="После" if before else "Макет RemoteViews" if row["coverage"]=="remote" else "Элемент скрыт" if row["coverage"]=="hidden" else "В приложении"
        media+=img(legend,row.get("usage_frame_path"))
        media+=img("Другой режим",row.get("secondary_frame_path"))
        media+=img("Рабочий стол",row.get("launcher_frame_path"))
        pixels=f'{row["width_px"]} × {row["height_px"]}'
        ram=spaced(row["argb_estimate_bytes"])
        size=spaced(row["bytes"])
        oldsize=row.get("bytes_before")
        iconidx=row["icon_index"]
        detail=e(row["Статические ссылки"] or row.get("code_reference") or "Прямых ссылок не обнаружено")
        stat=f'<p class="meta">{pixels} px &nbsp;·&nbsp; {size} байт &nbsp;·&nbsp; ARGB {ram} байт</p>'
        notice="verified" if row["confirmed"] else "limited"
        cell=f'<div class="cell"><p class="{notice}">{e(status)}</p><h3>{e(row["title_ru"])}</h3><code>{e(rid)}</code><p>{e(row["review_ru"])}</p>{stat}'
        cell+=f'<details><summary>Источник и проверка</summary><p>{ref("Файл приложения",source)} · Проверка {e(row["from_run"])}</p><p>{detail}</p><p class="meta">{e(row["dimension_basis_ru"])}. SHA-256</p><code>{row["sha256"]}</code></details></div>'
        parts.append(f'<article data-ok="{row["confirmed"]}">{cell}<div class="media">{media}</div></article>')
    parts.append("</section>")
extra=[
("Выбор оформления","evidence/context/actual-settings.webp","evidence/after/actual-settings.webp"),
]
for key,title in [("welcome-1","Первая вкладка"),("prayer-1","Выбор города"),("limits-3","Лимиты")]:
    options=[f"evidence/before/zoom-{key}.webp",f"evidence/before/actual-zoomed-{key}.webp"]
    bef=next((x for x in options if (ROOT/x).is_file()),None)
    assert bef,key
    extra.append((title,bef,f"evidence/zoomtest/zoom-{key}.webp"))
parts.append('<section id="additional"><h2>Ещё четыре пары</h2><p>Эти экраны дополняют 30 пар руководства. Кадры в каждой паре сняты в одном разрешении и масштабе.</p>')
for title,left,right in extra:
    assert dimensions(ROOT/left)==dimensions(ROOT/right),(title,left,right)
    parts.append('<div class="pair"><h3>'+e(title)+'</h3><div class="media">'+img("До",left)+img("После",right)+'</div></div>')
parts.append('</section>')
text_remote=Path("tools/verification/resource-remote.json")
remote=json.loads(text_remote.read_text())
save_rows(ROOT/"remote-images.csv",remote,["field","name_ru","code_reference","review_ru","example"])
parts.append('<section id="external"><h2>Изображения с сервера</h2><p>Эти поля не входят в 104 файла. Проверены обращения из кода и отдельные состояния синтетических данных. Удалённая фототека продавцов не запрашивалась. '+ref("Отдельная таблица","remote-images.csv")+'</p>')
for x in remote:
    imgfile=x.get("example")
    if imgfile:assert (ROOT/imgfile).is_file(),imgfile
    parts.append('<div class="pair"><div><h3>'+e(x["name_ru"])+'</h3><code>'+e(x["field"])+'</code><p>'+e(x["review_ru"])+'</p><p class="meta">'+e(x["code_reference"])+'</p></div><div class="media">'+img("Тестовый пример",imgfile)+'</div></div>')
parts.append('<div class="pair"><div><h3>Ошибка загрузки одного фото</h3><p>Первое изображение недоступно. После повторной попытки можно перейти ко второму изображению, затем вернуться к первому. Снимок формы заменяет товар в тестовых данных.</p></div><div class="media">'+img("Фото недоступно","synthetic/03-product.png")+img("Следующее фото","synthetic/03-product-2.png")+'</div></div>')
parts.append('<div class="pair"><div><h3>Задержка при обновлении каталога</h3><p>Приложение сохранило прежний каталог после неполного ответа. Повторный запрос с искусственной задержкой заменил его валидной копией. Проверка проводилась с тестовыми данными.</p></div><div class="media">'+img("Неполный ответ","placements/06-partial.webp")+img("Получены новые данные","placements/06-recovered.webp")+'</div></div>')
parts.append("""</section><footer>Размер ARGB рассчитан для одной копии при четырёх байтах на пиксель. Для XML это размер проверочной растеризации. Сумма значений не отражает потребление памяти процессом.</footer></main>
<script>
const q=document.querySelector('#query'), only=document.querySelector('#only'), found=document.querySelector('#found');
function refresh() {
 const words=q.value.trim().toLocaleLowerCase('ru').split(/\\s+/);
 let n=0;
 for(const el of document.querySelectorAll('article')) {
    const txt=el.textContent.toLocaleLowerCase('ru');
    el.hidden=(only.checked && el.dataset.ok!=='0') || !words.every(x=>txt.includes(x));
    if(!el.hidden)n++;
 }
 for(const group of document.querySelectorAll('.group'))group.hidden=!group.querySelector('article:not([hidden])');
 found.value=n+' из 104';
}
q.addEventListener('input',refresh);
only.addEventListener('change',refresh);
</script></body></html>""")
(ROOT/"index.html").write_text("\n".join(parts))


info=f"""# ZikrTime • 104 файла графики Android

[Открыть галерею](index.html) · [Реестр](asset-images-104.csv) · [Фото с сервера](remote-images.csv) · [Контрольные суммы](SHA256SUMS.txt)

Для просмотра распакуйте архив целиком и откройте index.html в браузере. Страница работает без подключения к сети. Изображения кликабельны, поиск работает по имени, пути и тексту результата. Снимки руководства показаны рядом при одном масштабе.

## Состав и результат

На срезе {BASE} обнаружено 104 файла. Получилось 46 растров и 58 XML. Общий объём исходников {total} байт. Три ночных варианта XML хранятся отдельно, поэтому идентификатором служит путь от app/src/main. Одинаковое содержимое двух файлов не объединялось.

| Проверка | Файлы |
|---|---:|
| На экранах приложения или ОС | {counts['screen']} |
| В действующих макетах Android RemoteViews | {counts['remote']} |
| Отдельная отрисовка без подтверждённого экрана | {counts['render']} |
| В действующем интерфейсе скрыты | {counts['hidden']} |
| Активное место использования не найдено | {counts['no-use']} |
| Остались без однозначного результата | {counts['uncertain']} |

Размещение подтверждено у {verified} из 104 ресурсов. Для остальных {blocked} в таблице указаны ограничения. В частности, отсутствие прямой ссылки не доказывает невозможность динамического обращения.

{unshown}

Идентификаторы соответствуют общему каталогу. Подробные ссылки проверены по текущим файлам Kotlin и XML. Статические ссылки показывают места обращения из исходного кода, включая скрытые компоненты и прежние макеты. Один ресурс может относиться к нескольким частям приложения. В таблице каждая широкая сцена пейзажа помещена в раздел сцен один раз, даже если на неё ссылается WidgetArt. В разделе виджетов находятся сами 18 XML, а песочные часы проходят по разделу значков.

На широком экране 1920 × 1080 обрезана вершина правого минарета на дневном и ночном фоне главного экрана. При настройке положения пейзажа следует сохранить пространство под текст слева. Для фотографии места молитвы в коде не найден отдельный индикатор ошибки. Обе особенности отмечены в соответствующих строках.

## Как читать доказательства

- source_path ведёт к оригиналу из приложения. SHA-256 и Git blob проверены для каждой записи. Величина bytes относится к текущему файлу. Исторический bytes_before унаследован для 75 строк первой проверки, у остальных пуст.
- native_detail_path для растров открывает оригинал, для XML — отдельную отрисовку Android или лист 39 значков. Встроенный SVG в HTML лишь определяет видимую ячейку листа. На нём используется контрастный цвет для демонстрации контура. Цвет в интерфейсе показан во второй колонке. Где собственного размера у XML нет, задан проверочный прямоугольник. В частности, кнопка сброса имеет 48 × 48 dp, плашки 96 × 30 dp, полоса 180 × 8 dp и заполнение 60 %.
- Для получения оценки ARGB_8888 ширина умножена на высоту и на 4. Для XML указан размер диагностической растеризации при 480 или 420 dpi. Дополнительные буферы, масштабирование, сжатие и кэш приложения в эту оценку не входят. Это не измерение памяти процесса.
- usage_frame_path указывает на кадр применения или на экран, где код скрывает элемент. Колонки confirmed и coverage_ru различают эти случаи. Файлы remote сняты на Android 15 методом RemoteViews.apply для реальных макетов и отрисованы в их целевом размере. Проверены квадратный 160 × 190 dp и широкий 340 × 90 dp, системная и явно выбранная темы. Их точную связь с режимом подтверждают light.tsv и dark.tsv в evidence104. Отдельные скриншоты рабочего стола иллюстрируют тип виджета в более раннем запуске, конкретный системный вариант по ним не определяется.
- Снимки продуктов и комнат используют тестовые записи. Четыре поля изображений с сервера приведены отдельно от файлов APK. Синтетические проверки подтвердили возможность повторить загрузку при недоступном фото, перейти к следующему и вернуться. Отдельно проверена задержка при повторном получении каталога. Задержка поступления самих фотографий не измерялась. Текущие фотографии продавцов и реальные магазины по сети не запрашивались. Для встроенной справки оставлены три исходных примера магазина.
- Реестр исходных 75 файлов, [подробности правок](audit-dec/results/assetreview/README.md) и [34 пары](audit-dec/results/assetreview/pairs.md) включены без переписывания. Там описаны результаты предыдущей серии. Для текущего состояния см. asset-images-104.csv. Все 75 файлов совпали побайтно с 6017ba2. Снимки первой серии соответствуют проверявшимся тогда версиям интерфейса. Полная пересъёмка 75 материалов на 6017ba2 не проводилась.
- В 34 парах показаны 30 шагов руководства, 3 полноэкранных примера и переключатель тем. В справке заменены 27 кадров, три исходных примера магазина сохранены. На остальных неизменённых ресурсах в эту серию не добавлены искусственные пары.

## Запуски GitHub Actions

- [50553577273](https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/50553577273) — общий индекс файлов и проверка совпадения исходников.
- [50551470003](https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/50551470003) — архив 75 ресурсов и предыдущие серии съёмки.
- [{PROBE}](https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/{PROBE}) — исходные PNG, 19 дополнительных Android XML, 12 макетов, главная и другие экраны.
- [{PLACEMENT}](https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/{PLACEMENT}) — тестовая комната, широкие экраны и проверка ссылок.
- [50541056872](https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/50541056872) — рабочий стол. [50544588918](https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/50544588918) — синтетический магазин.
- [50540251469](https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/50540251469) — значок в шторке уведомлений.

В двух новых сериях приложение работало на изолированном Android 15 с отключённым звуком. До установки APK установлены политики запрета исходящих соединений IPv4 и IPv6, отключены интерфейсы и проверено отсутствие активной сети по умолчанию. В архиве сохранены диагностические кадры. Проверочные activity и CI остаются на отдельной ветке. Рабочее приложение в рамках составления общей таблицы не изменялось.
"""
(ROOT/"README.md").write_text(info)
(ROOT/REPORT/"README-104.md").write_text(info.replace("](index.html)","](../../../index.html)").replace("](remote-images.csv)","](../../../remote-images.csv)").replace("](SHA256SUMS.txt)","](../../../SHA256SUMS.txt)").replace("](audit-dec/results/assetreview/","]("))
published=Path("audit-dec/results/assetreview")
published.mkdir(parents=True,exist_ok=True)
for path in ["asset-images-104.csv","remote-images.csv"]:
    shutil.copyfile(ROOT/path,published/path)
(published/"README-104.md").write_text(info.replace("[Открыть галерею](index.html)","[Архив с галереей](https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/"+os.environ["GITHUB_RUN_ID"]+")").replace(" · [Контрольные суммы](SHA256SUMS.txt)","").replace("](audit-dec/results/assetreview/","](https://github.com/ibragimvisaevv-cloud/ZikrTime/blob/b378d36ab04cc1072827e66c72e7fb2403f0242e/audit-dec/results/assetreview/"))
checks=[]
for p in sorted(ROOT.rglob("*")):
    if not p.is_file():continue
    assert not p.is_symlink() and p.suffix.lower() not in {".apk",".aab",".jks",".keystore",".pem",".p12",".zip",".env"}
    rel=p.relative_to(ROOT).as_posix()
    if rel=="SHA256SUMS.txt":continue
    checks.append(hashlib.sha256(p.read_bytes()).hexdigest()+"  "+rel)
(ROOT/"SHA256SUMS.txt").write_text("\n".join(checks)+"\n")
print("Checked package files",len(checks))
