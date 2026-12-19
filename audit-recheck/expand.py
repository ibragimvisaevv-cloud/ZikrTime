from report_tools import *
base=Path(sys.argv[1])
assert base.name in ('archive','deliver')
is_full=base==full
if is_full:
    external=''
    label='Полный архив · 2 424 исходных снимка и 26 повторных'
    files='Все исходные файлы доступны без подключения к сети. Во вкладке «Вопросы» выберите «Все правки» и нужный язык. Откройте карточку, чтобы увидеть снимки.'
else:
    external=os.environ['GALLERY_URL']
    assert re.fullmatch(r"https://github\.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/\d+/artifacts/\d+",external)
    label='Компактный архив · 303 русских снимка и 26 повторных пар'
    files='Чтобы открыть изображения, распакуйте архив целиком. В компактной версии есть русские снимки и все 26 повторных пар. Остальные изображения доступны в полном архиве.'
shutil.copytree(extra,base/'repeat')
copy(base/'SHA256SUMS.txt',base/'ORIGINAL-SHA256SUMS.txt')
if is_full:
    for name in ['source-index.csv','screen-matches.csv','screens.csv']:
        if (base/'data'/name).is_file():
            assert sha(base/'data'/name)==sha(small/'data'/name)
        else:
            copy(small/'data'/name,base/'data'/name)
    records=rows(base/'repeat/selected-2424.csv')
    assert len(records)==len({r['SHA-256 кадра'] for r in records})==2424
    for r in records:
        assert sha(base/r['Путь в полной галерее'])==r['SHA-256 кадра']
        assert sha(base/r['Путь первого файла'])==r['SHA-256 первого файла']
    assert len(list((base/'screens').rglob("*.jpg")))==2424
else:
    assert len(list((base/'screens').rglob("*.jpg")))==303
site=base/'ZikrTime-58-Questions.html'
data=json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>',read(site),re.S).group(1))
data['checked']={k:{i:True for i in v} for k,v in targets.items()}
assert len(data['b'])==450 and len(data['az'])==144
assert all(next(x for x in data['b'] if x['i']==i)['t'][k].get('u') for k,v in targets.items() for i in v)
raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
head=read(Path('audit-recheck/report.html')).replace('@@DATA@@',raw).replace('@@FULL@@',str(is_full).lower()).replace('@@ARCHIVE@@',external)
head=head.replace('@@FILES@@',files).replace('@@LABEL@@',label)
assert '@@' not in head
for name in ['ZikrTime-58-Questions.html','data/summary.json','README.md']:
    preserved=base/'previous'/name
    if name.endswith('.html'):
        preserved=preserved.with_suffix('.html.txt')
    copy(base/name,preserved)
put(site,head)
meta=base/'data/summary.json'
t=load(meta)
t['recheck']=load(extra/'summary.json')
t['attached_new_prompts']=26
t['attached_comparison_references']=26
t['attached_original_screen_set']=t.pop('attached_jpeg')
t['attached_jpeg']=len(list(base.rglob('*.jpg')))
t['unique_target_urls']=123
t['russian_chapter_links_per_language']=394
put(meta,json.dumps(t,ensure_ascii=False,indent=2))
note="""## Дополнение о повторном прохождении

В первом наборе на 2 424 файла приходилось 2 408 уникальных сумм. У 26 снимков пяти языков были совпадения с другими ID. Вопросы заново открыты в режиме тестирования Android. Для каждой позиции отдельно проверены точный текст на экране, совпадение области текста на последовательных кадрах и оба варианта выбора. Открывайте repeat/Android-26.html для покадрового сравнения. Все 26 повторных файлов имеют новые контрольные суммы. С учётом повторных снимков указатель repeat/selected-2424.csv содержит 2 424 разных хеша.

Все первоначальные снимки из соответствующего архива сохранены. В repeat/before дополнительно приложена копия каждого из 26 затронутых файлов. Таким образом, эти копии не увеличивают число уникальных кадров. В repeat/new лежат повторные снимки. Файл ORIGINAL-SHA256SUMS.txt фиксирует хеши первоначального архива. Предыдущие варианты отчёта, статистики и описания сохранены отдельно в previous. Для проверки текущей версии используйте SHA256SUMS.txt. Протоколы и код дополнительной проверки хранятся в repeat.

У 394 вопросов веб-ссылка открывает русский перевод суры целиком, в том числе из других языков приложения. Результат сопоставления с номерами сур приведён в data/source-index.csv. Доступность внешних адресов не проверялась.

"""
if not is_full:
    note+='[Полный архив со всеми снимками]('+external+')\n\n'
notes=read(base/'README.md')
notes=re.sub(r'Отчёт со всеми снимками доступен в \[полной версии\].*?\n\n','',notes)
notes=notes.replace("## Что лежит",note+"## Что лежит")
put(base/'README.md',notes)
seal(base)
