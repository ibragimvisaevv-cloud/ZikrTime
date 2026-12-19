"""Assemble evidence. This does not start Android or contact the app."""
from pathlib import Path
import csv, json, html, collections, sys, hashlib, re, struct
from xml.etree import ElementTree as ET
root=Path(sys.argv[1])
groups=sorted(p for p in root.iterdir() if p.is_dir() and (p/'isolation.jsonl').is_file())
html0=['''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ZikrTime · Лимиты</title>
<style>body{margin:auto;padding:3vw;background:#f8f6f1;max-width:1120px;color:#143233;font:16px/1.5 system-ui,sans-serif}h1{font-size:clamp(28px,5vw,62px);letter-spacing:-.04em;margin-bottom:8px}article{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:18px}article a{background:#fff;padding:6px;border-radius:12px;overflow-wrap:anywhere;font-size:13px}a{color:#0a7068;text-underline-offset:3px}img{width:100%;height:auto;border-radius:9px}hr{border:none;border-top:1px solid #c0cccc}nav{display:flex;flex-wrap:wrap;gap:14px;padding-block:16px}summary{cursor:pointer;color:#0a7068;margin-block:12px}code{overflow-wrap:anywhere}table{width:100%;border-collapse:collapse;font-size:14px}td{padding:10px;border-bottom:1px solid #d5dad6}.warning{color:#8f2f28}.success{color:#006852}</style><h1>ZikrTime · Лимиты</h1>
<p>Android 15 · подписанная версия 0.8.28 (58) · одноразовые профили Грозного без доступа к сети.</p>
<p>Два выбранных приложения Fixture blue и Fixture green делят лимит. Fixture control не выбрано. Для просмотра откройте нужный фрагмент и нажмите на кадр. Подробные результаты с фактическим временем доступны в журнале каждого устройства.</p>
<nav><a href="checks.csv">Реестр проверок CSV</a><a href="events.csv">Журнал событий CSV</a><a href="runs.csv">Версии и задания GitHub</a><a href="frames.csv">Размеры кадров</a><a href="timings.csv">Замеры времени</a></nav>
<p>Все устройства созданы с пустым хранилищем. Профиль «Разрешения через настройки Android» проверяет нажатия в системных окнах. Для остальных сценариев права выдаются средствами Android на эмуляторе. Устройство принимает команды по ADB, у приложения нет выхода в интернет. Проверки работают без доступа к хранилищу ZikrTime. Подпись проверена до установки. Хэш установленного файла сверен с исходным.</p>
<p>Один режим использует службу специальных возможностей, другой работает с разрешением на показ поверх окон. Во время выгрузки дерева UI Automator Android может временно отсоединить службу. Для проверки показаны отдельные кадры до, во время и после выгрузки.</p>''']
esc=html.escape
csvrows=[]
coverage=[]
verifyjob=[]
frames=[]
timings=[]
hashes=set()
known='fc1c65dec3d69679f89a8a351f3c7ce95bb09407bda861cd1e9c1adcb9b69bc5'
for folder in groups:
 tag=folder.name
 lines=[json.loads(line) for line in (folder/'isolation.jsonl').read_text().splitlines()]
 bystage={l['stage']:l for l in lines}
 net=all(bystage.get(k,{}).get('isolated') for k in ('before-install','after-install','after-test'))
 ip={l['tool'] for l in lines if l['stage']=='egress-deny' and l['verified']}
 assert net and ip=={'iptables','ip6tables'},tag
 identity=bystage['identical']
 actual=identity['installed']
 supplied=(folder/'SHA256SUMS.txt').read_text().split()[0]
 assert actual==identity['download']==supplied==known,tag
 hashes.add(actual)
 events=json.loads((folder/'events.json').read_text())
 assert any(e.get('sha256')==actual and str(e.get('api'))=='35' for e in events),tag
 complete=any(e['action']=='complete' for e in events)
 status='завершено' if complete else 'частично'
 times=[e['t'] for e in events if 't' in e]
 sections=collections.Counter(e['action'] for e in events)
 validation=[]
 def check(title,result,proof,req=True):
  coverage.append([tag,title,'подтверждено' if result else 'не подтверждено',proof])
  if req and not result:verifyjob.append([tag,title])
 def has(name):
  return (folder/(name+'.png')).is_file() and (folder/(name+'.png')).stat().st_size>10000
 def words(name):
  p=folder/(name+'.xml')
  if not p.exists():return []
  return [n.get('text','') for n in ET.parse(p).getroot().iter('node')]
 def by(verb):return [e for e in events if e['action']==verb]
 def yt(verb,key):return [e.get(key) for e in by(verb)]
 check('Нет IPv4 и IPv6 выхода, основной сети и маршрута',net and len(ip)==2,'isolation.jsonl, iptables-rules.txt, ip6tables-rules.txt')
 check('Хэш установленной копии совпадает с переданным файлом',identity['installed']==supplied,'isolation.jsonl, SHA256SUMS.txt')
 manifest=(folder/'package.txt').read_text()
 signer=(folder/'signature.txt').read_text()
 check('Выпуск 0.8.28 (58), подписанный ключом версии 57',"versionCode='58' versionName='0.8.28'" in manifest and "application-debuggable" not in manifest and "7ae126783c9417f9feeb15e05498eec466f97705f8b1831b4393754108502ccf" in signer,'signature.txt, package.txt')
 check('Нет аварийного завершения приложения в журнале Android', (folder/'crashes.txt').is_file() and 'com.zikrtime.app' not in (folder/'crashes.txt').read_text(errors='replace'),'crashes.txt')
 names=set(yt('screen','name'))
 def pic(title,name):
  check(title,name in names and has(name),name+'.png',complete)
 pic('Выбор двух учебных приложений','02-two-selected')
 pic('Минимальный дневной лимит 10 минут','03-minimum')
 check('Слайдер показывает десять минут',any(e['action']=='limit-controls' and any(re.match(r'^10\s*мин',s) for s in e['texts']) for e in events),'events.json · limit-controls',complete)
 if tag.startswith('signed-focus-'):
  # These intervals are measured independently, not inferred from the Android label.
  elapsed=yt('segment','all')
  if elapsed and len(elapsed[-1])==3:
   segments=elapsed[-1]
   validation.append('Основной интервал до первой блокировки. Fixture blue — '+str(segments[0][1])+' с, контроль — '+str(segments[1][1])+' с, Fixture green — '+str(segments[2][1])+' с. Первичные открытия приложений до начала измерения также входят в системную статистику.')
   for pkg,amount in segments:timings.append([tag,'До первого лимита',pkg,amount])
  for sec in yt('second-limit','elapsed'):
   timings.append([tag,'Последний непрерывный интервал до повторной блокировки после проверки доступа и перезапуска','dev.zikraudit.green',sec])
  pic('Пробная блокировка и обычная кнопка завершения','06-demo')
  pic('Третье приложение вне лимита','07-unselected')
  pic('Суммарный лимит исчерпан','08-exhausted')
  pic('Повторная блокировка после выхода','08-still-exhausted')
  check('Обычный лимит 10 минут',any(s.count('10 мин')>=2 for s in words('08-exhausted')),'08-exhausted.xml',complete)
  pic('Вопросы из экрана блокировки','09-quiz-start')
  check('Один неверный, затем три верных ответа. Сообщение о десяти минутах',sections['award']==1 and yt('response','expectedRight')==[False,True,True,True] and any('10 мин' in s for s in words('12-credit')),'events.json · response и award',complete)
  for b in ('14-balance','15-after-force-stop'):
   check('Баланс, одно начисление +10 минут '+('после остановки процесса' if b.startswith('15') else 'до остановки процесса'),any('заработано сегодня +10 мин' in s for s in words(b)),b+'.xml',complete)
  pic('Доступ ко второму приложению','17-both-unlocked')
  pic('Повторная блокировка на 20 минутах','18-bonus-exhausted')
  check('Повторный предел 20 минут',any(s.count('20 мин')>=2 for s in words('18-bonus-exhausted')),'18-bonus-exhausted.xml',complete)
  pic('Ограничение повторно применяется к первому приложению','19-exhausted-again')
  check('Запись прохождения викторины', (folder/'round.mp4').is_file() and (folder/'round.mp4').stat().st_size>10000,'round.mp4',False)
 if tag=='signed-continuity-overlay':
  check('После первой остановки тот же вопрос с ответом',any(v['index']==1 and v['same'] for v in by('restored')),'restored-1.xml',complete)
  check('После третьего ответа восстановление до нажатия «Завершить»',any(v['index']==3 and v['same'] for v in by('restored')),'restored-3.xml',complete)
  check('Один результат на 10 минут',len(by('credited'))==1 and any('10 мин' in z for z in words('receipt')),'receipt.xml',complete)
  check('Смена конфигурации и возврат в портретную ориентацию',len(set(yt('configuration','root')))==2,'rotation-1.xml, rotation-0.xml',complete)
  check('Одна надбавка до и после холодного старта',len(by('continuity-balance'))==2 and all('заработано сегодня +10 мин' in d for d in yt('continuity-balance','value')),'balance-before-stop.xml, balance-after-stop.xml',complete)
 if tag.startswith('signed-pauses-'):
  pic('Длительность паузы на намаз','06-zuhr-settings')
  pic('Время до зухра, учебное приложение доступно','07-before-dhuhr')
  pic('Пауза в 12:30 по Грозному','08-prayer')
  pic('Та же пауза во втором приложении','09-prayer-both')
  check('Сохранение в дневнике после перезапуска',any('journal_state_DHUHR_DONE' in z for z in yt('daily-journal','items')),'11-restarted-journal.xml',complete)
  pic('Мягкая пауза с пропуском','13-soft')
  pic('Пустое намерение','14-custom-empty')
  check('Длинное намерение ограничено 120 символами',120 in yt('custom-length','length'),'15-custom-150.xml',complete)
  pic('Независимая пауза второго приложения','17-second-app')
  pic('Строгий режим без пропуска','19-strict')
  check('Ограничение минуты учитывает время на экране',any(79<=v<=95 for v in yt('strict-expired','elapsed')),'events.json · strict-expired',complete)
  pic('Отключение паузы','21-disabled')
 if tag=='signed-settings-overlay':
  for op in ('GET_USAGE_STATS','SYSTEM_ALERT_WINDOW'):
   check('Переключение через системную панель '+op,any(e['action']=='user-grant' and e['op']==op and 'allow' in e['verified'] for e in events),'native-'+op+'-result.png, events.json',complete)
  pic('Открытие пояснения о службе','disclosure')
 if tag=='signed-settings-a11y':
  validation.append('На трёх снимках до, во время и после команды выгрузки видно «Настройка завершена». В XML при этом временно появляется «Защита не активна». В этом состоянии учитывайте фактическую блокировку и видимый экран.')
  for phase in ('before','during','after'):pic('Состояние службы и подписи · '+phase,'probe-0-'+phase)
 check('Сценарий закончен',complete,'events.json · complete',False)
 for item in events:
  kind=item['action']
  if kind=='restored':validation.append(f"Вопрос № {item['index']} восстановлен после остановки процесса вместе с ответом.")
  if kind=='disabled-by-android-after-force-stop':
   validation.append('После принудительной остановки Android очистил разрешение службы специальных возможностей. Панель показала «Нужны разрешения телефона». Баланс +10 сохранился. Для проверки второго лимита служба была включена повторно средствами Android на эмуляторе.')
   check('Предупреждение при потере разрешения после остановки процесса',any('Нужны разрешения телефона' in z for z in words('15-after-force-stop')),'15-after-force-stop.xml',complete)
   check('Автоматическое возобновление работы службы специальных возможностей после принудительной остановки',False,'events.json · disabled-by-android-after-force-stop',False)
  if kind=='signed-round':
   assert sections['question']==sections['response']==4 and sections['balance']>=2 and sections['award']==1
   assert yt('response','expectedRight')==[False,True,True,True]
   validation.append('Один неверный и три верных ответа. +10 минут до и после остановки процесса.')
  if kind=='second-limit':validation.append('Второе исчерпание общего лимита. '+item['texts'][2])
  if kind=='user-grant':validation.append('Выдано через настройки Android. '+item['op'])
  if kind=='prayer-complete':validation.append('Пауза на зухр. Подтверждение в дневнике после перезапуска.')
  if kind=='strict-expired':validation.append(f"Минута в строгом режиме. Прошло {item['elapsed']} с, включая переключение на контрольное приложение.")
  if kind=='failed':validation.append('Проверить место остановки в журнале событий и в failure.png.')
  csvrows.append([tag,kind,item['t'],json.dumps(item,ensure_ascii=False)])
 labels={'signed-continuity-overlay':'Сохранение ответа и защита от повторного начисления','signed-focus-a11y':'Блокировка через службу специальных возможностей','signed-focus-overlay':'Блокировка поверх окон','signed-settings-overlay':'Разрешения через настройки Android','signed-settings-a11y':'Влияние UI Automator на службу','signed-pauses-overlay':'Намаз и осмысленная пауза'}
 html0.append(f'<hr><h2>{esc(labels.get(tag,tag))}</h2><p>{status} · {max(times):.1f} с · {len(events)} событий</p>')
 html0.extend('<p>'+esc(v)+'</p>' for v in validation)
 html0.append('<nav>')
 for p in ['events.json','isolation.jsonl','SHA256SUMS.txt','signature.txt','round.mp4','crashes.txt','usage.txt']:
  if (folder/p).is_file():html0.append(f'<a href="{tag}/{p}">{p}</a>')
 html0.append('</nav><details><summary>Посмотреть проверки профиля</summary><table>')
 for g,ttl,state,proof in coverage:
  if g!=tag:continue
  result='success' if state=='подтверждено' else 'warning'
  html0.append(f'<tr><td>{esc(ttl)}</td><td class="{result}">{state}</td><td>{esc(proof)}</td></tr>')
 html0.append('</table></details><details><summary>Посмотреть кадры</summary><article>')
 used=set()
 # A repeated locator capture has the same file name; only the last capture survives.
 latest={e['name']:e for e in events if e['action']=='screen'}
 for e in sorted(latest.values(),key=lambda d:d['t']):
  name=e['name'];fn=folder/(name+'.png')
  if not fn.is_file() or fn in used:continue
  used.add(fn)
  with fn.open('rb') as png:
   first=png.read(24)
  assert first[:4]==b'\x89PNG',fn
  width,height=struct.unpack('>II',first[16:24])
  frames.append([tag,name,e['t'],width,height,fn.stat().st_size])
  ref=f'{tag}/{name}.png'
  html0.append(f'<a href="{ref}"><img loading="lazy" alt="{name}" src="{ref}">{e["t"]:.1f} с · {name}</a>')
 html0.append('</article></details>')
 print(tag,status,max(times),len(used),validation)
 for name in ['probe-0-before','probe-0-during','probe-0-after','07-settings-restored-before-dump','07-settings-restored-during-dump','14-balance-before-dump','14-balance-during-dump','15-after-force-stop-before-dump','failure']:
  if tag not in ('signed-focus-a11y','signed-settings-a11y') and name!='failure':continue
  file=folder/(name+'.png')
  if not file.exists():continue
  import subprocess as sp, base64
  data=sp.check_output(['java','-Djava.awt.headless=true','-cp','focus-report','Thumb',str(file)])
  print('PAIR',tag,name,base64.b64encode(data).decode())
with (root/'timings.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['Профиль','Интервал','Пакет','Секунды']);w.writerows(timings)
with (root/'frames.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['Профиль','Кадр','Секунды','Ширина','Высота','Байты']);w.writerows(frames)
print('SIZES',collections.Counter((x[0],x[3],x[4]) for x in frames))
assert len(hashes)==1,hashes
with (root/'events.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['Профиль','Событие','Секунды','Данные']);w.writerows(csvrows)
html0.append('<hr><p>SHA-256 установленного APK</p><code>'+next(iter(hashes))+'</code></html>')
(root/'index.html').write_text('\n'.join(html0))
with (root/'checks.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['Профиль','Проверка','Итог','Подтверждение']);w.writerows(coverage)
print('VALIDATION',verifyjob)
print('CHECKS',collections.Counter(r[2] for r in coverage))
print('FILES',len(groups),'HASH',hashes)
assert not verifyjob, verifyjob
