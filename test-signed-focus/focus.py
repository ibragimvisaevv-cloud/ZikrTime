from common import *
def timed():
 # Count only uninterrupted foreground fragments, with unselected control in between.
 segments=[]
 for pkg,length in [(A,282),(C,17),(B,355)]:
  start(pkg);starttime=time.monotonic();last=starttime
  while time.monotonic()-starttime<length:
   time.sleep(2)
   current=fg()
   if 'BlockActivity' in current:break
   if pkg not in current:raise RuntimeError(('foreground changed',current))
   if time.monotonic()-last>45:
    event('measure',pkg=pkg,elapsed=round(time.monotonic()-starttime,1),window=current)
    last=time.monotonic()
  segments.append([pkg,round(time.monotonic()-starttime,2)])
  event('segment',all=list(segments))
  if 'BlockActivity' in current:break
 waitwin('BlockActivity',5)
 t=see('08-exhausted','Лимит на сегодня исчерпан');event('limit',texts=texts(t))
 assert len(segments)==3 and 585<segments[0][1]+segments[-1][1]<618,segments
def button(key):
 for i in range(10):
  t=ui();n=node(t,key)
  if n is not None:
   x,y,b,d=bounds(n)
   if d-y>32 and y<.86*H and d>.08*H:return t,n
   if d<.08*H:swipe(False);continue
  shell('input','swipe',W//2,int(H*.7),W//2,int(H*.46),510)
 raise AssertionError((key,texts(t)[:32]))
def solve(ix,finish,wrong):
 for i in range(5):
  t=ui()
  n=node(t,'learning_question')
  if n is not None:break
  if node(t,'learning_finish') is not None or node(t,'learning_next') is not None:swipe(False)
 assert n is not None,texts(t)
 qs=[q for q in bank if q['q']==n.get('text')]
 if len(qs)>1:qs=[q for q in qs if set(q['options']) & set(texts(t))]
 assert len(qs)==1,(len(qs),texts(t))
 q=qs[0]
 event('question',question=q['id'],index=ix,visible=n.get('text'))
 expected=(q['answer']+int(wrong))%len(q['options'])
 t,n=button(q['options'][expected])
 screen('09-choice-'+str(ix),t)
 click(n,('wrong-' if wrong else 'right-')+str(ix))
 t=ui()
 screen('10-response-'+str(ix),t)
 key='learning_finish' if finish else 'learning_next'
 res=button(key)
 event('response',question=q['id'],selected=expected,expectedRight=not wrong,feedback=texts(t)[:16],nextButton=key)
 for i in range(3):
  t,n=res;screen('11-continue-'+str(ix),t)
  click(n,'advance')
  time.sleep(1.0)
  t=ui()
  if node(t,key) is None:
   if not finish:
    n=node(t,'learning_question')
    if n is not None:assert n.get('text')!=q['q'],q['q']
   return
  if node(t,'learning_question') is not None and node(t,'learning_question').get('text')!=q['q']:return
  swipe();res=button(key)
 raise RuntimeError('No quiz advance')
def balance(label):
 section(label)
 t,n=find('~заработано сегодня',6)
 screen(label,t)
 event('balance',label=label,texts=texts(t)[:36])
 assert re.search(r'заработано сегодня \+10 мин',n.get('text')),n.attrib
def reward():
 tap('~Ответить на 3',3)
 t=ui();screen('09-quiz-start',t)
 if node(t,'learning_level_1') is not None:
  tap('learning_level_1');tap('learning_level_confirm',4)
 for ix in range(4):solve(ix,ix==3,ix==0)
 t=see('12-credit','~добавлено.*10')
 event('award',texts=texts(t))
 tap('Готово',2)
 start(A);time.sleep(6);waitwin(A);screen('13-unlocked')
 balance('14-balance')
 shell('am','force-stop',P)
 balance('15-after-force-stop')
 start(A);time.sleep(6);waitwin(A);screen('16-first-unlocked')
 start(B);time.sleep(5);waitwin(B);screen('17-both-unlocked')
 event('signed-round',credit=10,persisted=True)
def expire():
 # Real elapsed time, ordinary unmodified device clock, same day.
 if mode=='a11y':
  cfg=shell('settings','get','secure','enabled_accessibility_services')
  if 'BlockerService' not in cfg:
   event('disabled-by-android-after-force-stop',state=cfg)
   start(P);only_a11y();start(B)
 service_report('after-credit')
 tstart=time.monotonic();last=tstart
 while time.monotonic()-tstart<625:
  time.sleep(2)
  w=fg()
  if 'BlockActivity' in w:break
  assert B in w,w
  if time.monotonic()-last>60:
   event('bonus-measure',elapsed=round(time.monotonic()-tstart,2),window=w);last=time.monotonic()
 elapsed=time.monotonic()-tstart
 waitwin('BlockActivity',5)
 t=see('18-bonus-exhausted','Лимит на сегодня исчерпан')
 event('second-limit',elapsed=round(elapsed,2),texts=texts(t))
 assert 545<elapsed<610,elapsed
 assert any(s.count('20 мин')>=2 for s in texts(t)),texts(t)
 back();start(C);time.sleep(6);waitwin(C)
 start(A);waitwin('BlockActivity',12);see('19-exhausted-again','Лимит на сегодня исчерпан')
def run():
 prepare()
 grant_standard()
 demo()
 if mode=='a11y':only_a11y()
 else:
  assert 'allow' in shell('cmd','appops','get',P,'SYSTEM_ALERT_WINDOW')
  assert 'BlockerService' not in shell('settings','get','secure','enabled_accessibility_services')
  service_report('overlay-verified')
 timed()
 # A second launch cannot clear an exhausted budget.
 back();time.sleep(2);event('back',window=fg())
 start(C);time.sleep(3);waitwin(C)
 start(A);waitwin('BlockActivity',12);see('08-still-exhausted','Лимит на сегодня исчерпан')
 rec=subprocess.Popen(['adb','shell','screenrecord','--size','540x1170','--time-limit','145','--bit-rate','900000','/sdcard/round.mp4'])
 try:reward()
 finally:
  subprocess.run(['adb','shell','pkill','-INT','screenrecord'],timeout=5)
  try:
   rec.wait(timeout=8)
   adb('pull','/sdcard/round.mp4',str(out/'round.mp4'))
  except Exception:event('optional-video-unavailable')
 expire()
 assert 'Process: '+P not in shell('logcat','-b','crash','-d')
 assert not any(('am_crash' in s or 'am_anr' in s) and P in s for s in shell('logcat','-b','events','-d').splitlines())
 event('complete',tested=mode)

guarded(run)
