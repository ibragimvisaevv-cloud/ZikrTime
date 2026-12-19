#!/usr/bin/env python3
"""Seal mobile or complete report. Preserve original JPEGs without recompression."""
from pathlib import Path
import csv, hashlib, json, os, re, shutil, sys

mode=sys.argv[1]
assert mode in {'full','compact'}
full=mode=='full'
base=Path('archive' if full else 'deliver')
root=Path('audit-bank')
langkeys='ru en az kk ky tg tr uz'.split()
targets=json.loads((root/'quiz-ids.json').read_text())
assert len(set(targets))==len(targets)==101
def read(p):
    return p.read_text(encoding="utf-8-sig")
def rows(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t" if p.suffix==".tsv" else ","))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,text):
    p.write_text(text,encoding="utf-8")
def paths(out):
    return sorted(f for f in out.rglob('*') if f.is_file() and f.name!='SHA256SUMS.txt')
def paste(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(src,dst)
if full:
    shutil.copytree("deliver",base,ignore=shutil.ignore_patterns("screens"))
    prefix=Path("app/src/main/assets/quiz")
    references=rows(Path('evidence/others/attempts.csv'))
    sessions=rows(Path('evidence/others/rounds.csv'))
    screenmap=[]
    for lang in langkeys:
        for folder,ver in [(Path('before'),'57'),(Path('.'),'58')]:
            paste(folder/prefix/(lang+'.json'),base/'sources'/ver/(lang+'.json'))
        origin=Path('evidence')/lang
        if lang!='ru':
            assert rows(origin/'quizproof/items.tsv')==[x for x in references if x['lang']==lang],lang
            assert [dict(lang=lang,**x) for x in rows(origin/'quizproof/rounds.tsv')]==[x for x in sessions if x['lang']==lang],lang
        for stage in ('preinstall','prelaunch','after'):
            p=origin/('route-proof-'+stage+'.txt')
            state=read(p)
            assert "uid=0" in state and re.search(r'(?m)^enabled\s*$',state) and re.search(r'(?mi)^Active default network:\s*none\s*$',state)
            assert re.search(r'(?m)^eth0\s+DOWN',state) and 'IP -4' in state and 'IP -6' in state
            assert not re.search(r'(?m)^\s*(default|0\.0\.0\.0/0|::/0)( |$)',state)
            paste(p,base/'protocols'/lang/p.name)
        manifests=list(origin.glob("*.apk.txt"))
        assert len(manifests)==2 and all('android.permission.INTERNET' not in read(m) and m.stat().st_size>0 for m in manifests)
        assert 'OK (2 tests)' in read(origin/'instrument.txt')
        for f in manifests+[origin/'instrument.txt',origin/'quizproof/items.tsv',origin/'quizproof/rounds.tsv',origin/'quizproof/info.tsv']:
            paste(f,base/'protocols'/lang/f.name)
        for qid in targets:
            for slot,label in [('prompt','Вопрос'),('feedback','Пояснение'),('source','Источник')]:
                f=qid+'-'+slot+'.jpg'
                src=origin/'quizproof'/f
                assert src.is_file() and src.read_bytes().startswith(b'\xff\xd8\xff'),(lang,f)
                dst=base/'screens'/lang/f
                paste(src,dst)
                assert sha(src)==sha(dst)
                screenmap.append([qid,lang,label,dst.relative_to(base).as_posix(),dst.stat().st_size,sha(dst)])
        print("Matched ordinary UI files and Android records",lang)
    assert len(screenmap)==2424
    with (base/'data/screens.csv').open('w',encoding='utf-8-sig',newline='') as h:
        w=csv.writer(h,delimiter=';')
        w.writerow(['ID','Язык','Этап','Расположение','Размер в байтах','SHA-256'])
        w.writerows(screenmap)
    print("JPEG",len(screenmap),"source files, unique digests",len(set(x[-1] for x in screenmap)))
    external=''
else:
    external=os.environ['GALLERY_URL']
    assert re.fullmatch(r"https://github\.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/\d+/artifacts/\d+",external),external
for name in ('bundle.py','JpegAudit.java','README.md','repeat.yml'):
    paste(root/name,base/'tools'/name)
paste(Path('.github/workflows/quiz-register.yml'),base/'tools'/'quiz-register.yml')
if not full:
    paste(Path('archive/tools/quiz-register.yml'),base/'tools'/'gallery.yml')
site=base/'ZikrTime-58-Questions.html'
md=base/'README.md'
head=read(site)
assert head.count('@@FULL@@')==head.count('@@ARCHIVE@@')==1
head=head.replace('@@FULL@@',str(full).lower()).replace('@@ARCHIVE@@',external)
intro=read(md)
if full:
    head=head.replace('Распакуйте архив целиком, чтобы открывались 303 снимка и локальные таблицы. Ссылки на дополнительные языки ведут к отдельным архивам GitHub Actions.',
             'В этом архиве 2 424 снимка. Откройте «Вопросы», выберите «Все правки» и нужный язык. Для каждого из 101 вопросов доступны три снимка. Для просмотра достаточно распаковать архив.')
    head=head.replace('<div id="allScreens" class="downloads"></div>','<div id="allScreens" class="downloads"><a href="data/screens.csv" download>Указатель снимков</a></div>')
    head=head.replace('<h1>Вопросы и азкары</h1>', '<h1>Вопросы и азкары</h1><p>Полная версия · 2 424 снимка на 8 языках</p>')
    intro=re.sub(r'Для русских вопросов[^\n]+','Полная версия включает все 2 424 снимка на восьми языках. Во вкладке «Вопросы» выберите «Все правки» и откройте нужную карточку. Внизу находятся три оригинальных снимка, которые открываются на весь экран. Полный указатель хранится в data/screens.csv. В sources собраны исходные файлы 57 и 58, а в protocols сохранены журналы по языкам.',intro)
else:
    intro=intro.replace('## Что лежит','Отчёт со всеми снимками доступен в [полной версии]('+external+').\n\n## Что лежит')
save(site,head)
save(md,intro)
totals=base/'data/summary.json'
t=json.loads(read(totals))
t['attached_jpeg']=len(list((base/'screens').rglob('*.jpg')))
t['attached_photo_languages']=langkeys if full else ['ru']
assert t['attached_jpeg']==(2424 if full else 303)
save(totals,json.dumps(t,ensure_ascii=False,indent=2))
manifest="\n".join(f"{sha(p)}  {p.relative_to(base).as_posix()}" for p in paths(base))+"\n"
save(base/'SHA256SUMS.txt',manifest)
print("SEALED",mode,len(paths(base)),"files",t['attached_jpeg'],"screenshots")
