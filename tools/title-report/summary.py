from pathlib import Path
import csv, json, re, html
D=Path('headings')
cells=[]
pictures=[]
for mode in ('regular','compact'):
 for lang in ('ru','en','uz','tg','kk','ky','az','tr'):
  data=[]
  for phase in ('before','after'):
   path=D/mode/phase/(lang+'.json')
   if not path.exists(): continue
   data.append(json.loads(path.read_text()))
  if len(data)!=2: continue
  b,a=data
  bounds=b.get('top')or[0,0,0,0]
  bounds2=a.get('top')or[0,0,0,0]
  def item(obj,key):
   return obj.get(key,'')
  row=[lang,mode,b.get('title'),a.get('title'),b.get('click'),a.get('click'),a.get('button'),a.get('heading'),a.get('ok'),a.get('layout'),a.get('collapsedLayout'),(bounds[3]-bounds[1])/2,(bounds2[3]-bounds2[1])/2,b.get('failure'),a.get('failure')]
  cells.append(row)
  print('ZTEVIDENCE',row)
  pictures.append(f'<section><h2>{lang} · {mode}</h2><code>{html.escape(str(a.get("layout")))}</code><div class="grid">')
  for phase,name,step in [('before','До','01-title'),('after','После','01-title'),('after','При прокрутке','02-compact')]:
   loc=f'{mode}/{phase}/{lang}/{step}'
   if (D/(loc+'.jpg')).exists():
    pictures.append(f'<figure><figcaption>{name} · <a href="{loc}.json">Узлы</a></figcaption><a href="{loc}.jpg"><img alt="{lang} {mode} {name}" loading="lazy" src="{loc}.jpg"></a></figure>')
  pictures.append('</div></section>')
with (D/'headings.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f)
 w.writerow(['language','mode','old_text','new_text','opened_via_bottom_before','opened_via_bottom_after','bottom_label','semantic_heading','verified','expanded_metrics','collapsed_metrics','height_before_dp','height_after_dp','old_error','new_error'])
 w.writerows(cells)
page='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ZikrTime · Заголовки</title><style>body{font:17px/1.5 system-ui;background:#f1f5f1;color:#163936;max-width:1240px;margin:auto;padding:2vw}h1{font-size:clamp(2rem,4vw,3rem)}a{color:#106447}section{margin-top:3em}h2{margin-bottom:0}code{overflow-wrap:anywhere}figure{padding:1vw;background:white;border-radius:12px;margin:0}figcaption{padding:8px 0}img{width:100%}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1vw;margin-top:.7em}@media(max-width:600px){.grid{grid-template-columns:1fr}}</style><h1>ZikrTime · Заголовки на экране 300 dp</h1><p>Android 15 · плотность 320 dpi · 600 × 1280 px. Regular соответствует светлой теме и шрифту 100 %, compact — тёмной теме и 140 %. Открывайте снимок, чтобы увидеть исходные пиксели.</p><p><a href="headings.csv">Все замеры</a> · Число строк и переполнение измерены самим Compose при раскладке. До исправления доступна только высота в дереве Android и снимок.</p>'''
(D/'index.html').write_text(page+''.join(pictures)+'</html>',encoding='utf8')
print('verified',sum(bool(x[8])for x in cells),'of',len(cells))
