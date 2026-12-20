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
def run():
 prepare()
 grant_standard()
 prayer()
 assert 'Process: '+P not in shell('logcat','-b','crash','-d')
 assert not any(('am_crash' in s or 'am_anr' in s) and P in s for s in shell('logcat','-b','events','-d').splitlines())
 event('complete',tested=mode)

guarded(run)
