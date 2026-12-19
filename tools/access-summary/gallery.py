from pathlib import Path
import json,html
D=Path(__file__).parent
tr=html.escape
f=['''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ZikrTime · Проверка доступности</title><style>body{background:#e8f1ee;color:#153a33;font:17px/1.5 system-ui;max-width:1020px;margin:auto;padding:2vw}h1{font-size:clamp(1.7em,5vw,3.2em);line-height:1.04}h2{font-size:1.25em;margin:2.5rem 0 0.6rem}article{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2vw}figure{padding:1vw;background:white;border-radius:12px;margin:0}img{width:100%;display:block}figcaption{font-size:.92em;padding:.6em 0;overflow-wrap:anywhere}a{color:#0a655a;text-decoration-thickness:1px}nav{background:#fff;border-radius:12px;padding:1em}nav a{display:inline-block;margin:.3em}h2 span{float:right}summary{cursor:pointer}small{display:block;color:#50756a}</style><h1>ZikrTime<br>Первое открытие и поиск города</h1><p>Android 15 · Эмулятор Google APIs · Без сети и звука. Нажмите на экран, чтобы открыть оригинал. Под ним доступны узлы Android в том же состоянии.</p><nav><a href="README.md">Выводы</a> <a href="profiles.csv">16 пар прогонов</a> <a href="journeys.csv">Проверки</a> <a href="accessible-nodes.csv">Узлы</a> <a href="bounds.csv">Размеры</a> <a href="talkback-focus.csv">Фокус TalkBack</a> <a href="localized-ui.csv">Строки</a> <a href="icon-buttons.csv">Кнопки</a></nav><nav>''']
langs=[('ru','Русский'),('en','English'),('uz','O‘zbekcha'),('tg','Тоҷикӣ'),('kk','Қазақша'),('ky','Кыргызча'),('az','Azərbaycanca'),('tr','Türkçe')]
for l,name in langs+[('reader','TalkBack'),('rotation','Поворот и жесты')]:
 f.append(f'<a href="#{l}">{name}</a>')
f.append('</nav>')
def group(h,pairs):
 f.append(f'<h3>{tr(h)}</h3><article>')
 for label,base in pairs:
  p=Path(base+'.jpg')
  if not (D/p).exists():continue
  link=p.as_posix();label=tr(label)
  f.append(f'<figure><a href="{link}"><img loading="lazy" src="{link}" alt="{label}"></a><figcaption>{label} · <a href="{p.with_suffix(".json").as_posix()}">Узлы Android</a></figcaption></figure>')
 f.append('</article>')
for l,name in langs:
 f.append(f'<h2 id="{l}"><span><a href="#">↑</a></span>{name}</h2>')
 for profile,n in [('compact','320 dp · тёмная тема · шрифт 140 %'),('regular','360 dp · светлая тема · шрифт 100 %')]:
  def pair(tag):return [(tx,f'{x}-{profile}/{l}/{tag}')for x,tx in [('before','До'),('after','После')]]
  group(n,pair('06-typed'))
  f.append('<details><summary>Остальные шаги на этом устройстве</summary>')
  for tag,title in [('01-welcome','Начало'),('02-language','Выбор языка'),('03-city','Выбор города'),('05-keyboard','Появление клавиатуры'),('07-back','Возврат к языку')]:
   group(title,pair(tag))
  group('Подтверждение выбора', [('Касание с открытой клавиатурой',f'after-{profile}/{l}/08-city-confirm'),('Переход к расписанию',f'after-{profile}/{l}/09-schedule')])
  f.append('</details>')
f.append('<h2 id="reader">TalkBack</h2>')
for s in ('01-return','05-step-1','05-step-2'):
 group(s,[(t,f'reader-{k}/ru/{s}')for t,k in [('До','before'),('После','after')]])
f.append('<h2 id="rotation">Длинное название, поворот и навигация</h2>')
group('Русский язык',[(v.stem,v.with_suffix('').relative_to(D).as_posix())for v in sorted((D/'rotation-after/ru').glob('*.jpg'))])
group('Клавиатура и системные кнопки',[(v.stem,v.with_suffix('').relative_to(D).as_posix())for v in sorted((D/'keyboard-after/ru').glob('*.jpg'))])
f.append('</html>')
(D/'index.html').write_text(''.join(f),encoding='utf8')
