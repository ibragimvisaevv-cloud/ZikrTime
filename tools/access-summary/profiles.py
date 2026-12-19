from pathlib import Path
import csv, json, os, html, collections
D=Path(__file__).parent
def read(p):
 return json.loads(p.read_text('utf8'))
def save(fn,headers,rows):
 with (D/(fn+'.csv')).open('w',newline='',encoding='utf-8-sig')as f:
  w=csv.writer(f);w.writerow(headers);w.writerows(rows)
def values(folder):return {v['lang']:v for v in (read(x)for x in sorted((D/folder).glob("??.json")))}
def load(tag):
 a=values(tag+'-regular');b=values(tag+'-compact')
 return {(v['profile'],lang):v for x in [a,b]for lang,v in x.items()}
def rec(v):
 return [int(bool(v.get(k)))for k in ['icon','start_translation','title_translation','city_translation','ime','keyboard_focused','system_back']]
def profile(data):
 for k,v in sorted(data.items()):
  print(k,v['input_label_after'] if 'input_label_after'in v else v.get('failure','?'),v.get('result_name'),v.get('picked'),v.get('picked_closed_ime'),v.get('exit_label'))
before=load('before')
after=load('after')
print('pairs',len(before),len(after))
profile(after)
if before.keys()!=after.keys():
 raise RuntimeError('missing profile')
rows=[];audit=[];roles=[]
def desc(v):
 return (' • '.join(x[0][1] for x in v['tab_order']if x)) or 'нет'
def heading(v,k):
 return ' • '.join(v['heads'].get(k,[]))
def check(v):
 return dict(lang=v['lang'],profile=v['profile'],icon=v['icon'],trans=all(v.get(key) for key in ['start_translation','title_translation','city_translation']),theme=v['theme']==v['theme_expected'],title=bool(heading(v,'02-language') and heading(v,'03-city')),ime=v['ime'],focus=v['keyboard_focused'],back=v['system_back'],tabs=[r[0][0] for r in v['tab_order']if r]==['theme_quick_toggle','onboarding_next','theme_quick_toggle'],label=v['input_empty']in v['input_label_after'],result=v.get('keyboard_result_visible',False),picked=v.get('picked'),opened=v.get('schedule_title'))
for key,b in sorted(before.items()):
 a=after[key]
 aa,bb=check(a),check(b)
 profile,lang=key
 print(key,aa)
 if not aa['result'] or not aa['picked'] or not aa['label'] or not aa['focus'] or not aa['ime'] or not aa['back'] or not aa['trans'] or not aa['theme'] or not aa['opened'] or not a['picked_closed_ime'] or not a['before_choose_ime'] or not aa['tabs']:
  print('Review:', key)

 run1='https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/50546756065'
 run2='https://github.com/ibragimvisaevv-cloud/ZikrTime/actions/runs/50548903399'
 rows.append([*key, b.get('theme'),a.get('theme'),b['welcome'],a['welcome'],*rec(b),*rec(a),desc(b),desc(a),heading(b,'02-language'),heading(a,'02-language'),heading(b,'03-city'),heading(a,'03-city'),b['input_empty'],b['input_label_after'],a['input_label_after'],int(aa['label']),int(bb['result']),int(aa['result']),a.get('before_choose_ime'),a.get('picked'),a.get('picked_closed_ime'),a.get('schedule_title'),a.get('exit_label'),a.get('choice_description'),a.get('choice_localized'),a.get('radio_labels_localized'),a.get('result_bounds'),a.get('result_tall'),a.get('failure'),run1,run2])
 for name,pre,post,proof in [('язык надписей стартового экрана, выбора языка и города',bb['trans'],aa['trans'],'01-welcome'),('кнопка темы',bb['theme'],aa['theme'],'01-welcome'),('Tab с аппаратной клавиатуры',desc(b),desc(a),'01-welcome'),('доступность заголовков',bb['title'],aa['title'],'02-language'),('подпись после ввода',bb['label'],aa['label'],'06-typed'),('первый результат над клавиатурой',bb['result'],aa['result'],'06-typed'),('системное возвращение к выбору языка',bb['back'],aa['back'],'07-back'),('выбор города при открытой клавиатуре','строка скрыта',aa['picked'],'09-schedule'),('состояние найденного города на языке интерфейса','нет доступа к результату',a.get('choice_description'),'06-typed'),('доступная высота результата не меньше 48 dp','нет доступа к результату',a.get('result_tall'),'06-typed')]:
  def link(phase):
   t=Path(phase+'-'+profile)/lang/(proof+'.json')
   return t.as_posix() if (D/t).exists() else ''
  audit.append([lang,profile,'Первый запуск',name,pre,post,link('before'),link('after')])
 for phase in ('before','after'):
  for target in ['01-welcome','02-language','03-city','04-search','05-keyboard','06-typed','07-back','08-city-confirm','09-schedule','10-home','11-reader']:
   file=D/(phase+'-'+profile)/lang/(target+'.json')
   if not file.exists():continue
   tree=read(file)
   for x in tree:
    if x[5] or x[14] or x[15] or x[17] or x[11] or x[24] or 'RadioButton' in x[3]:
     sub=[]
     for r in tree[x[0]:]:
      if r!=x and r[22]<=x[22]:break
      for j in [2,4,19,20]:
       if r[j] and r[j] not in sub:sub.append(r[j])
     roles.append([phase,profile,lang,target,x[1],x[3],x[25],x[19],x[24],x[18],' '.join(sub),x[5],x[13],x[14],x[15],x[17],x[16],x[12],x[23],x[7],x[8],x[9],x[10],min(x[9]-x[7],x[10]-x[8])/2])
hdr='icon start_translation language_translation city_translation keyboard keyboard_focus system_back'.split()
save('profiles',['profile','language','theme_before','theme_after','start_before','start_after',*('before_'+k for k in hdr),*('after_'+k for k in hdr),'tab_before','tab_after','title_2_before','title_2_after','title_3_before','title_3_after','initial_label','typed_before','typed_after','label_preserved','visible_before','visible_after','ime_when_picked','picked','ime_closed_after_pick','timing_title','reader_exit','choice_description','choice_localized','radio_labels_localized','bounds_px','result_at_least_48dp','harness_error','before_run','after_run'],rows)
save('journeys',['язык','профиль','экран','проверка','до','после','узлы до','узлы после'],audit)
save('accessible-nodes',['phase','profile','language','screen','tag','class','role_description','state_description','checkable','screen_reader_focusable','label_or_value','clickable','focusable','input_focus','heading','accessibility_focus','selected','checked','enabled','left_px','top_px','right_px','bottom_px','visible_min_side_dp'],roles)
print('totals',len(rows),len(audit),len(roles))

fields='index viewIdResourceName text className contentDescription clickable scrollable left top right bottom editable checked focusable focused heading selected accessibilityFocused screenReaderFocusable stateDescription hintText paneTitle depth enabled checkable roleDescription password'.split()
(D/'fields.json').write_text(json.dumps({i:k for i,k in enumerate(fields)},indent=2))
reader=[]
for phase in ('reader-before','reader-after'):
 for evt in read(D/phase/'events.json'):
  if evt.get('pkg')!='com.zikrtime.app':continue
  focus=evt['focused']
  reader.append([phase,evt['step'],' • '.join(x['text']for x in focus),' • '.join(x['id']for x in focus),any(x['heading']for x in focus),' • '.join(evt['headings']),phase+'/ru/'+evt['step']+'.json'])
save('talkback-focus',['phase','step','focused_text','focused_item','focused_heading','visible_headings','nodes'],reader)
print('focus rows',len(reader))
sizes=[]
for profile,lang in sorted(after):
 for name in ['01-welcome','02-language','03-city','06-typed','09-schedule','11-reader']:
  fn=D/('after-'+profile)/lang/(name+'.json')
  if not fn.exists():continue
  r=read(fn)
  for n in r:
   if n[1] in ('onboarding_next','theme_quick_toggle','onboarding_back','city_search','choose_city_grozny','quran_exit_fullscreen'):
    w,h=(n[9]-n[7])/2,(n[10]-n[8])/2
    sizes.append([profile,lang,name,n[1],w,h,min(w,h)>=48,fn.relative_to(D).as_posix()])
save('bounds',['profile','language','screen','tag','width_dp','height_dp','at_least_48dp','source'],sizes)
print('measured',len(sizes),'below',[(x[3],x[4],x[5])for x in sizes if not x[6]][:8])

def evidence_count(label,func):
 n=sum(bool(func(v)) for v in after.values())
 print(label,n,'of',len(after))
evidence_count('located',lambda v:v.get('keyboard_result_visible'))
evidence_count('picked',lambda v:v.get('picked')and v.get('before_choose_ime')and v.get('picked_closed_ime')and v.get('schedule_title'))
evidence_count('city choice',lambda v:v.get('choice_localized'))
evidence_count('radio choice',lambda v:v.get('radio_labels_localized'))
evidence_count('tab sequence',lambda v:check(v)['tabs'])
evidence_count('launcher icon',lambda v:v.get('icon'))
evidence_count('dialog heading',lambda v:check(v)['title'])
for (profile,lang),v in sorted(after.items()):
 print('CHOICE',profile,lang,v.get('choice_description'),v.get('result_name'),v.get('radio_labels'),v.get('result_bounds'))
