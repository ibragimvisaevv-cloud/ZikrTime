from common import *
def tag_data(t):
 return [n.get('resource-id') for n in t.iter('node') if n.get('resource-id')]
def scrolltap(key,scroll=6):
 t,n=find(key,scroll)
 x,y,b,d=bounds(n)
 if y>.85*H or d-y<40:
  shell('input','swipe',W//2,int(H*.7),W//2,int(H*.45),515)
  t,n=find(key,2)
 click(n,key)
def at(s,tag):
 t,n=find(tag,5)
 screen(s,t)
 event('observed',label=s,labels=texts(t)[:27],tags=tag_data(t)[:25])
 return t
def journal(label):
 shell('am','force-stop',P)
 start(P);time.sleep(3)
 t=ui()
 if node(t,'home_change_city') is None:tap('Намаз',attempt=4)
 scrolltap('home_prayer_journal')
 t,n=find('journal_date',3)
 for i in range(5):
  items=[v for v in tag_data(t) if v.startswith('journal_state_')]
  if any(re.match('journal_state_(D|Z)HU?HR_',v) for v in items):break
  if len(items)>=4:break
  swipe();t=ui()
 screen(label,t)
 event('daily-journal',label=label,items=items,visible=texts(t)[:25])
 assert any(v.startswith(('journal_state_DH','journal_state_ZU')) and v.endswith('_DONE') for v in items),items
 back()
def prayer():
 tap('focus_settings_open',4)
 t,_=find('Длительность паузы',8)
 screen('06-zuhr-settings',t)
 assert any(re.match(r'^15\s*мин',s) for s in texts(t)),texts(t)
 event('settings',visible=texts(t))
 back();time.sleep(1)
 # 12:30 Grozny, UTC+03. Compare against absolute time on device, no clock changes after installation.
 deadline=int(datetime.datetime(2026,12,19,9,30,tzinfo=datetime.timezone.utc).timestamp())
 clock=lambda:int(shell('date','+%s'))
 assert clock()<deadline-8
 start(A);waitwin(A);screen('07-before-dhuhr')
 while clock()<deadline-3:
  assert A in fg(),fg()
  time.sleep(2)
 event('before-prayer',seconds=clock()-deadline,window=fg())
 waitwin('BlockActivity',18)
 delta=clock()-deadline
 t=see('08-prayer','Я совершил намаз')
 event('prayer',seconds=delta,texts=texts(t),zone=shell('getprop','persist.sys.timezone'))
 assert 0<=delta<12
 assert node(t,'Зухр') is not None
 assert any('12:45' in v and 'UTC+03:00' in v for v in texts(t)),texts(t)
 assert node(t,'~Ответить на 3') is None
 back();time.sleep(2)
 start(C);time.sleep(5);waitwin(C)
 start(B);waitwin('BlockActivity');t=see('09-prayer-both','Я совершил намаз')
 tap('Я совершил намаз')
 time.sleep(2.2)
 start(A);time.sleep(6);waitwin(A)
 start(B);time.sleep(6);waitwin(B);screen('10-after-ack')
 journal('11-restarted-journal')
 event('prayer-complete')
def intentional():
 tap('Лимиты',attempt=4)
 scrolltap('focus_settings_open')
 # The explanatory text is a visible child of the clickable switch row.
 scrolltap('~При открытии выбранного приложения',8)
 t=at('12-pause-on','~Контроль работает')
 scrolltap('Мягкий режим')
 back();time.sleep(2)
 start(C);time.sleep(6);waitwin(C)
 start(A);waitwin('PauseActivity')
 t=at('13-soft','pause_skip')
 assert 'Fixture blue' in texts(t)
 scrolltap('pause_skip')
 scrolltap('Своё намерение')
 t,n=find('android.widget.EditText',4)
 click(n,'custom');time.sleep(.6)
 back();time.sleep(.7)
 t,n=find('pause_open',6)
 screen('14-custom-empty',t)
 assert n.get('enabled')=='false',n.attrib
 t,n=find('android.widget.EditText',-5)
 click(n,'custom');time.sleep(.7)
 shell('input','text','Q'*150);time.sleep(.6);back()
 t,n=find('android.widget.EditText',-3)
 screen('15-custom-150',t)
 event('custom-length',length=len(n.get('text','')))
 assert len(n.get('text',''))==120,n.attrib
 scrolltap('pause_duration_1');scrolltap('pause_open')
 waitwin(A);time.sleep(5);waitwin(A);screen('16-first-session')
 start(B);waitwin('PauseActivity');t=at('17-second-app','pause_skip')
 assert 'Fixture green' in texts(t)
 scrolltap('pause_exit');time.sleep(3)
 assert 'launcher' in fg().lower(),fg()
 start(P);time.sleep(3)
 if node(ui(),'focus_choose_apps') is None:tap('Лимиты',attempt=3)
 scrolltap('focus_settings_open');scrolltap('Строгий режим',10)
 screen('18-strict-selected',ui());back();time.sleep(2)
 start(B);waitwin('PauseActivity')
 t=at('19-strict','pause_done')
 assert node(t,'pause_skip') is None
 scrolltap('pause_done')
 scrolltap('Найти конкретную информацию')
 scrolltap('pause_duration_1')
 scrolltap('pause_open')
 waitwin(B)
 # Deliberately change foreground and return. A wall clock timer would expire earlier.
 t0=time.monotonic();time.sleep(18);waitwin(B)
 start(C);time.sleep(23);waitwin(C);start(B);waitwin(B)
 deadline=t0+99
 while time.monotonic()<deadline and B in fg():time.sleep(1.0)
 waitwin('PauseActivity',7)
 elapsed=round(time.monotonic()-t0,2)
 t=at('20-foreground-only','pause_done')
 event('strict-expired',elapsed=elapsed,background=23)
 assert 79<=elapsed<=95,elapsed
 scrolltap('pause_disable')
 time.sleep(4);start(A);time.sleep(7);waitwin(A)
 start(B);time.sleep(7);waitwin(B);screen('21-disabled')
 event('intentional-complete')
def run():
 prepare()
 grant_standard()
 prayer()
 intentional()
 assert 'Process: '+P not in shell('logcat','-b','crash','-d')
 assert not any(('am_crash' in s or 'am_anr' in s) and P in s for s in shell('logcat','-b','events','-d').splitlines())
 event('complete',tested=mode)

guarded(run)
