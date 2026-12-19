from pathlib import Path
import json,re,subprocess,sys,time,traceback,xml.etree.ElementTree as ET,zipfile,hashlib,datetime
P='com.zikrtime.app'
APPS=['dev.zikraudit.'+s for s in ('blue','green','control')]
A,B,C=APPS
out=Path('evidence')
out.mkdir(exist_ok=True)
version=int(sys.argv[1])
mode=sys.argv[2]
assert mode in ('overlay','a11y')
t0=time.monotonic()
e=[]
W=1080
H=2340
with zipfile.ZipFile("target.apk") as apk: bank=json.loads(apk.read('assets/quiz/ru.json'))['questions']
def adb(*args,timeout=40):
 return subprocess.check_output(['adb',*map(str,args)],timeout=timeout)
def shell(*args):return adb('shell',*args).decode().strip()
def event(action,**data):
 entry=dict(t=round(time.monotonic()-t0,2),action=action,**data)
 e.append(entry);print('FOCUS '+json.dumps(entry,ensure_ascii=False),flush=True)
 (out/'events.json').write_text(json.dumps(e,ensure_ascii=False,indent=2))
def screen(name,tree=None):
 (out/(name+'.png')).write_bytes(adb('exec-out','screencap','-p'))
 if tree is not None:ET.ElementTree(tree).write(out/(name+'.xml'),encoding='UTF-8')
 event('screen',name=name)
def texts(tree):
 return [s for node in tree.iter('node') for s in [node.get('text') or node.get('content-desc') or node.get('resource-id')] if s]
def ui():
 time.sleep(.65)
 for i in range(4):
  try:
   data=adb('exec-out','uiautomator','dump','/dev/tty',timeout=15)
   return ET.fromstring(data[data.index(b'<?xml'):data.index(b'</hierarchy>')+12])
  except Exception:time.sleep(.35)
 raise RuntimeError('UI hierarchy not ready')
def bounds(n):return [int(y) for y in re.findall(r'-?\d+',n.get('bounds'))]
def node(tree,key):
 for n in tree.iter('node'):
  x,y,b,d=bounds(n)
  if min(W,b)<=max(0,x) or min(H,d)<=max(0,y):continue
  if key=='Грозный' and n.get('class')=='android.widget.EditText':continue
  if key in (n.get('resource-id'),n.get('text'),n.get('content-desc'),n.get('class')):return n
  if key.startswith('~') and re.search(key[1:],(n.get('text') or '')+' '+(n.get('content-desc') or ''),re.I):return n
 return None
def swipe(up=True):
 start,end=(.70,.30) if up else (.30,.70)
 shell('input','swipe',W//2,int(H*start),W//2,int(H*end),470)
def find(key,scroll=0,attempt=2):
 for i in range(attempt+abs(scroll)):
  tree=ui();n=node(tree,key)
  if n is not None:return tree,n
  if i>=attempt-1 and scroll:swipe(scroll>0)
 raise RuntimeError(str((key,texts(tree)[:30])))
def see(name,key):
 tree,_=find(key,0,3);screen(name,tree)
 return tree
def click(n,key):
 x,y,b,d=bounds(n);tx=(max(0,x)+min(W,b))//2;ty=(max(0,y)+min(H,d))//2
 shell('input','tap',tx,ty);event('tap',key=key,x=tx,y=ty)
def tap(key,scroll=0,attempt=2):
 tree,n=find(key,scroll,attempt)
 click(n,key)
def back():shell('input','keyevent','4');time.sleep(.4)
def fg():
 for i in range(8):
  s=shell('dumpsys','window','windows')
  line=next((l.strip() for l in s.splitlines() if 'mCurrentFocus=' in l),'') or next((l.strip() for l in shell('dumpsys','window').splitlines() if 'mCurrentFocus=' in l),'')
  if line and 'mCurrentFocus=null' not in line:return line
  time.sleep(.2)
 return line
def start(pkg):
 if pkg==P:args=['-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER','-n',P+'/.MainActivity']
 else:args=['-n',pkg+'/android.app.Activity']
 shell('am','start','-W',*args);event('start',pkg=pkg,window=fg())
def permission(op,mode):
 shell('cmd','appops','set',P,op,mode)
 event('permission',op=op,mode=mode,actual=shell('cmd','appops','get',P,op)[:160])
def service_report(label):
 dump=shell('dumpsys','accessibility')
 (out/(label+'-services.txt')).write_text(dump)
 svc=[' '.join(l.split())[:260] for l in dump.splitlines() if 'BlockerService' in l]
 event('connected',label=label,status=svc[:4],window=fg())
def section(label):
 start(P)
 time.sleep(3)
 raw=ui()
 if node(raw,'focus_test_toggle') is not None or node(raw,'Маркер перемещения') is not None:
  back();time.sleep(1.2)
 raw=ui()
 if node(raw,'focus_choose_apps') is None:
  tap('Лимиты',attempt=4)
 time.sleep(3.0)
 service_report(label+'-before')
 screen(label+'-before-dump')
 raw,_=find('focus_choose_apps',-3)
 screen(label+'-during-dump',raw)
 event('status',label=label,visible=texts(raw)[:28])
 time.sleep(4)
 service_report(label+'-after')
 screen(label+'-after-dump')
 return raw
def waitwin(key,seconds=13):
 until=time.monotonic()+seconds
 while time.monotonic()<until:
  w=fg()
  if key in w:
   event('foreground',expected=key,actual=w);return
  time.sleep(.55)
 raise RuntimeError((key,w))
def basic():
 shell('wm','size',str(W)+'x'+str(H));shell('wm','density',360)
 shell('settings','put','system','time_12_24','24')
 shell('settings','put','system','accelerometer_rotation',0)
 shell('settings','put','system','user_rotation',0)
 shell('settings','put','system','screen_off_timeout',1800000)
 shell('svc','power','stayon','true')
 shell('cmd','locale','set-app-locales',P,'--user','0','--locales','ru')
 shell('svc','wifi','disable');shell('svc','data','disable');shell('input','keyevent',82)
 event('device',version=version,sha256=hashlib.sha256(Path('target.apk').read_bytes()).hexdigest(),api=shell('getprop','ro.build.version.sdk'),clock=shell('date'),zone=shell('getprop','persist.sys.timezone'),installed=shell('pm','list','packages','-3')[:600])
 for p in (A,B,C):
  start(p);time.sleep(.5);waitwin(p)
 start(P)
 tap('onboarding_next',attempt=5);tap('onboarding_next');tap('android.widget.EditText',4)
 shell('input','text','Grozny');time.sleep(.8);back()
 tap('Грозный',5);tap('onboarding_next');tap('onboarding_next');tap('guide_skip')
 tap('Лимиты',attempt=4);see('01-no-usage','focus_choose_apps')
 tap('focus_choose_apps',2)
 for pkg in (A,B):tap('focus_app_'+pkg,4)
 t,_=find('focus_app_'+C,3)
 youtube=node(t,'focus_app_com.google.android.youtube')
 if youtube is not None and youtube.get('checked')=='true':click(youtube,'untick-default-youtube');t=ui()
 screen('02-two-selected',t)
 assert not any(node(t,'focus_app_'+k) is not None for k in ('android','com.android.settings',P))
 back()
 tap('focus_settings_open',4)
 t,slider=find('android.widget.SeekBar',3)
 x,y,b,d=bounds(slider)
 for pos in (x+5,x+15,x+2):
  shell('input','tap',pos,(y+d)//2)
  time.sleep(.5)
  t=ui()
  if any(re.match(r'^10\s*мин',s) for s in texts(t)):break
  shell('input','swipe',x+int(.13*(b-x)),(y+d)//2,max(0,x-45),(y+d)//2,700)
  t=ui()
  if any(re.match(r'^10\s*мин',s) for s in texts(t)):break
 event('limit-controls',texts=texts(t)[:20],slider=slider.attrib);screen('03-minimum',t)
 assert any(re.match(r'^10\s*мин',s) for s in texts(t)),texts(t)
 back()
 tap('~Ограничивать время',5)
 t=ui();screen('04-unavailable',t)
 event('missing-permissions',labels=texts(t)[:25])
 permission('GET_USAGE_STATS','allow');permission('SYSTEM_ALERT_WINDOW','allow')
 shell('input','keyevent',3)
 section('05-enabled')
def demo():
 tap('focus_settings_open',4)
 tap(r'~Проверить \(1 минут',11)
 start(B);waitwin('BlockActivity')
 t=ui();screen('06-demo',t);event('demo-controls',texts=texts(t)[:14])
 assert node(t,'Я совершил намаз') is None
 tap('Готово')
 time.sleep(.8)
 start(C);time.sleep(4.5);waitwin(C);screen('07-unselected')
 start(A);time.sleep(5)
 w=fg();event('after-test',actual=w)
 assert A in w,w
 shell('am','start','-a','android.settings.SETTINGS')
 time.sleep(4);waitwin('com.android.settings')


def only_a11y():
 target=P+'/.screentime.BlockerService'
 prior=shell('settings','get','secure','enabled_accessibility_services')
 assert prior in ('null','',target),prior
 shell('settings','put','secure','enabled_accessibility_services',target)
 shell('settings','put','secure','accessibility_enabled','1')
 time.sleep(4)
 state=shell('dumpsys','accessibility')
 assert 'BlockerService' in state
 event('accessibility-enabled',state=[v.strip()[:360] for v in state.splitlines() if 'BlockerService' in v][:6])
 permission('SYSTEM_ALERT_WINDOW','ignore')
 t=section('07-settings-restored')
 if not any('Fixture blue' in z and 'Fixture green' in z for z in texts(t)):find('~Fixture blue.*Fixture green',3)
 event('a11y-no-overlay',permission=shell('cmd','appops','get',P,'SYSTEM_ALERT_WINDOW'),service=shell('settings','get','secure','enabled_accessibility_services'))
 assert 'ignore' in shell('cmd','appops','get',P,'SYSTEM_ALERT_WINDOW')
 assert 'BlockerService' in shell('settings','get','secure','enabled_accessibility_services')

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
 basic()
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
try:run()
except BaseException:
 traceback.print_exc()
 try:
  t=ui();screen('failure',t);event('failed',window=fg(),texts=texts(t)[:33])

 except BaseException:traceback.print_exc()
 sys.exit(1)
finally:
 for name,args in {'crashes':['logcat','-b','crash','-d'],'services':['dumpsys','activity','services',P],'memory':['dumpsys','meminfo',P],'frames':['dumpsys','gfxinfo',P],'usage':['dumpsys','usagestats']}.items():
  try:(out/(name+'.txt')).write_bytes(adb('shell',*args))
  except Exception:pass
