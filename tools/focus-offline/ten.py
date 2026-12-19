from pathlib import Path
import json,re,subprocess,sys,time,traceback,xml.etree.ElementTree as ET,zipfile,hashlib,datetime
P='com.zikrtime.app'
APPS=['dev.zikraudit.'+s for s in ('blue','green','control')]
A,B,C=APPS
out=Path('evidence')
out.mkdir(exist_ok=True)
version=int(sys.argv[1])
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
def start(pkg,focus=False):
 if pkg==P:args=['-n',P+'/.MainActivity']+(['--ez','open_focus','true'] if focus else [])
 else:args=['-n',pkg+'/android.app.Activity']
 shell('am','start','-W',*args);event('start',pkg=pkg,window=fg())
def permission(op,mode):
 shell('cmd','appops','set',P,op,mode)
 event('permission',op=op,mode=mode,actual=shell('cmd','appops','get',P,op)[:160])
def prefs():
 root=ET.fromstring(adb('exec-out','run-as',P,'cat','shared_prefs/zikrtime.xml'))
 return {n.get('name'):(n.get('value') or ([m.text for m in n] if n.tag=='set' else n.text)) for n in root}
def showprefs(stage):
 if version==57:return
 d=prefs()
 event('settings',step=stage,state={k:v for k,v in d.items() if k in ['packages','limit','blocking','test_lock_until','apps_init','total_correct','total_answered','prayer_lock'] or k.startswith(('prayed_','lockoff_','bonus_','journal_'))})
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
 shell('input','text','Grozny');time.sleep(.65);back()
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
 showprefs('before-permission')
 permission('GET_USAGE_STATS','allow');permission('SYSTEM_ALERT_WINDOW','allow')
 shell('input','keyevent',3)
 start(P,True);time.sleep(2)
 see('05-enabled','focus_choose_apps')
 showprefs('enabled')
def demo():
 tap('focus_settings_open',4)
 tap(r'~Проверить \(1 минут',11)
 start(B);waitwin('BlockActivity')
 t=ui();screen('06-demo',t);event('demo-controls',texts=texts(t)[:14])
 if node(t,'Я совершил намаз') is not None:tap('Я совершил намаз')
 else:tap('Готово')
 time.sleep(.8);showprefs('after-test-ack')
 start(C);time.sleep(4.5);waitwin(C);screen('07-unselected')
 start(A);time.sleep(5)
 w=fg();event('after-test',actual=w)
 if 'BlockActivity' in w:back()
 shell('am','start','-a','android.settings.SETTINGS')
 time.sleep(4);waitwin('com.android.settings')
 showprefs('after-settings')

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
 start(P,True);time.sleep(3)
 panel=ui()
 if node(panel,'focus_test_toggle') is not None or node(panel,'Маркер перемещения') is not None:
  screen('07-settings-restored',panel)
  back();time.sleep(1.5)
 assert set(prefs()['packages'])=={A,B}
 assert prefs()['limit']=='10'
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
def current_session(scope='blocking'):
 return json.loads(prefs().get('learning_state_v1','{}'))['sessions'][scope]
def safe_button(key):
 t,n=find(key,6)
 if bounds(n)[1]>.74*H or bounds(n)[3]-bounds(n)[1]<30:
  swipe();t,n=find(key,3)
 return t,n
def solve(scope,ix,finish,wrong=False):
 t,n=find('learning_question',4)
 state=current_session(scope)
 qid=state['ids'][state['index']]
 q=next(q for q in bank if q['id']==qid)
 event('question',question=qid,scope=scope,index=ix,visible=n.get('text'),selected=state.get('selected'))
 assert q['q']==n.get('text')
 expected=(q['answer']+int(wrong))%len(q['options'])
 t,n=safe_button(q['options'][expected])
 click(n,('wrong-' if wrong else 'right-')+str(ix))
 t,n=safe_button('learning_finish' if finish else 'learning_next')
 state=current_session(scope)
 assert state['selected']==expected,state.get("selected")
 screen(scope+'-'+str(ix),t)
 return t,n,state
def advance(scope,n):
 old=current_session(scope)
 click(n,'advance')
 for retry in range(2):
  time.sleep(1.4)
  newer=current_session(scope)
  if old.get('stage')!=newer.get('stage') or newer.get('index')!=old.get('index'):return
  t=ui();ctrl=node(t,'learning_finish') if node(t,'learning_finish') is not None else node(t,'learning_next')
  if ctrl is None:break
  event('retry',key=ctrl.get("resource-id"),bounds=bounds(ctrl))
  if bounds(ctrl)[1]>.65*H:swipe()
  t,n=safe_button(ctrl.get("resource-id"));click(n,'repeat-advance')
 time.sleep(1)
 newer=current_session(scope)
 assert newer.get('index')!=old.get('index') or newer.get('stage')!=old.get('stage'),str((old['index'],texts(ui())[:30]))

def reward():
 tap('~Ответить на 3',3)
 t=ui();screen('09-quiz-start',t)
 if node(t,'learning_level_1') is not None:
  tap('learning_level_1');tap('learning_level_confirm',4)
 for ix in range(4):
  t,n,details=solve('blocking',ix,ix==3,wrong=ix==0)
  event('response',question=details["ids"][details["index"]],selected=details["selected"],expectedRight=ix>0)
  advance('blocking',n)
 t=see('12-credit','~добавлено.*10')
 event('award',texts=texts(t))
 showprefs('credited')
 tap('Готово',2);start(A);time.sleep(6);waitwin(A);screen('13-unlocked')
 start(P,True);time.sleep(1)
 panel=ui()
 if node(panel,'focus_test_toggle') is not None or node(panel,'Маркер перемещения') is not None:
  screen('13-settings-restored',panel)
  back()
  time.sleep(1)
 t,_=find('~заработано сегодня',6);screen('14-balance',t)
 event('balance',texts=texts(t)[:22]);showprefs('after-reopen')
 assert sum(int(v) for k,v in prefs().items() if k.startswith('bonus_'))==10
 shell('am','force-stop',P)
 start(P,True);time.sleep(3)
 start(A);time.sleep(6);waitwin(A);showprefs('after-process-kill')
 assert sum(int(v) for k,v in prefs().items() if k.startswith('bonus_'))==10
 assert prefs().get('total_correct')=='3' and prefs().get('total_answered')=='4'
 start(B);time.sleep(5);waitwin(B);screen('15-both-unlocked')
def run():
 basic()
 demo()
 assert not any(k.startswith(('prayed_', 'lockoff_')) for k in prefs())
 only_a11y()
 timed()
 # A second launch cannot clear an exhausted budget.
 back();time.sleep(2);event('back',window=fg())
 start(C);time.sleep(3);waitwin(C)
 start(A);waitwin('BlockActivity',12);see('08-still-exhausted','Лимит на сегодня исчерпан')
 reward()
 event('complete')
try:run()
except BaseException:
 traceback.print_exc()
 try:
  t=ui();screen('failure',t);event('failed',window=fg(),texts=texts(t)[:33])
  showprefs('failed')
 except BaseException:traceback.print_exc()
 sys.exit(1)
finally:
 for name,args in {'crashes':['logcat','-b','crash','-d'],'services':['dumpsys','activity','services',P],'memory':['dumpsys','meminfo',P],'frames':['dumpsys','gfxinfo',P],'usage':['dumpsys','usagestats']}.items():
  try:(out/(name+'.txt')).write_bytes(adb('shell',*args))
  except Exception:pass
