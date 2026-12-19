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
def reward():
 tap('~Ответить на 3',3)
 t=ui();screen('09-quiz-start',t)
 if node(t,'learning_level_1') is not None:
  tap('learning_level_1');tap('learning_level_confirm',4)
 for ix in range(4):
  t,n=find('learning_question',3);screen('10-question-'+str(ix),t);event('question-ui',texts=texts(t)[:20])
  match=[q for q in bank if q['q']==n.get('text')]
  if version!=57:
   state=json.loads(prefs().get("learning_state_v1","{}"))["sessions"]["blocking"]
   qid=state['ids'][state['index']]
   match=[q for q in match if q['id']==qid]
  assert len(match)==1,(len(match),n.attrib)
  q=match[0]
  answer=q['options'][(q['answer']+(ix==0))%4]
  event('question',question=q['id'],intended=answer,correct=ix>0)
  t,answerNode=find(answer,5)
  if bounds(answerNode)[1]>.95*H:swipe();t,answerNode=find(answer,3)
  click(answerNode,'answer-'+str(ix))
  t,button=find('learning_finish' if ix==3 else 'learning_next',6)
  if bounds(button)[1]>.95*H:
   swipe();t,button=find('learning_finish' if ix==3 else 'learning_next',2)
  screen('11-feedback-'+str(ix),t)
  click(button,'answer-continue')
 t=see('12-credit','~добавлено.*10')
 event('award',texts=texts(t))
 showprefs('credited')
 tap('Готово',2);start(A);time.sleep(6);waitwin(A);screen('13-unlocked')
 start(P,True);time.sleep(1);t,_=find('~заработано сегодня',6);screen('14-balance',t)
 event('balance',texts=texts(t)[:22]);showprefs('after-reopen')
from zoneinfo import ZoneInfo
from datetime import datetime as DateTime,timezone,timedelta
def clock():
 return DateTime.fromtimestamp(int(shell('date','+%s')),tz=timezone.utc)
def profile(phase,slot=0,limit=1,bonus=0,demo=0):
 # The only profile being modified is the disposable one in the debuggable CI build.
 shell('am','force-stop',P)
 shell('cmd','locale','set-app-locales',P,'--user','0','--locales','ru')
 shell('run-as',P,'mkdir','-p','shared_prefs')
 now=clock()
 xml=ET.Element('map')
 def entry(name,value):
  if isinstance(value,str): ET.SubElement(xml,'string',name=name).text=value
  elif isinstance(value,list):
   r=ET.SubElement(xml,'set',name=name)
   for s in value:ET.SubElement(r,'string').text=s
  else:
   kind='boolean' if type(value)==bool else 'float' if type(value)==float else 'long' if name=='test_lock_until' else 'int'
   ET.SubElement(xml,kind,name=name,value=str(value).lower())
 settings=dict(onboarded=True,guide_dismissed_v1=True,apps_init=True,language='ru',packages=[A,B],blocking=True,limit=limit,prayer_lock=phase=='prayer',prayer_lock_min=5,learning_level_v1='1',online_times=False,city_id='grozny',city='Грозный',lat=43.3178,lon=45.6949)
 if bonus:settings['bonus_'+shell('date','+%F')]=bonus
 if demo:settings['test_lock_until']=int(now.timestamp()+demo)*1000
 if phase=='prayer':
  selected=[]
  with zipfile.ZipFile("target.apk") as apk:
   data=[apk.read(name).decode().splitlines() for name in apk.namelist() if name.startswith('assets/prayer/') and name.endswith('.tsv') and name.count('/')==2]
   cities={x[0]:x for x in [r.split('\t') for r in apk.read('assets/cities_ru_regions.tsv').decode().splitlines()] if len(x)>5}
  cities['new_york']=['new_york','',40.7128,-74.006,'America/New_York','Нью-Йорк']
  for table in data:
   for row in table:
    z=row.split('\t')
    if len(z)!=8 or z[0] not in cities:continue
    city=cities[z[0]]
    if z[1]!=(now.astimezone(ZoneInfo(city[4])).date().isoformat()):continue
    for i,k in enumerate(['FAJR',None,'DHUHR','ASR','MAGHRIB','ISHA']):
     if k is None:continue
     original=DateTime.fromisoformat(z[1]+'T'+z[i+2]).replace(tzinfo=ZoneInfo(city[4]))
     delta=round(((now+timedelta(seconds=slot))-original).total_seconds()/60)
     if abs(delta)<=30:selected.append([abs(delta),z[0],k,delta,city,original])
  assert selected,now
  _,id,k,delta,city,original=min(selected)
  settings.update(city_id=id,city=city[5],lat=float(city[2]),lon=float(city[3]))
  settings['adj2_city_'+id+'_'+k]=delta
  event('prayer-case',city=id,prayer=k,now=str(now),source=str(original),offset=delta,start=str(original+timedelta(minutes=delta)))
 for name,value in settings.items():entry(name,value)
 payload=ET.tostring(xml,encoding='utf-8')
 subprocess.run(['adb','shell','-T','run-as',P,'tee','shared_prefs/zikrtime.xml'],input=payload,stdout=subprocess.DEVNULL,check=True)
 event('test-fixture',phase=phase,limit=limit,bonus=bonus,demo=demo)
 start(P,True);time.sleep(3.5)
 showprefs(phase)
def init():
 shell('wm','size',str(W)+'x'+str(H));shell('wm','density',360)
 shell('settings','put','system','time_12_24','24')
 shell('settings','put','system','accelerometer_rotation',0)
 shell('settings','put','system','user_rotation',0)
 shell('svc','power','stayon','true')
 shell('svc','wifi','disable');shell('svc','data','disable');shell('input','keyevent',82)
 permission('GET_USAGE_STATS','allow');permission('SYSTEM_ALERT_WINDOW','allow')
 event('device',version=version,sha256=hashlib.sha256(Path('target.apk').read_bytes()).hexdigest(),api=shell('getprop','ro.build.version.sdk'),clock=shell('date'),zone=shell('getprop','persist.sys.timezone'))
def combined():
 profile('limit')
 starts=[]
 for pkg,length in [(A,27),(C,9),(B,45)]:
  start(pkg)
  t=time.monotonic()
  while time.monotonic()-t<length:
   time.sleep(1)
   active=fg()
   if 'BlockActivity' in active:break
   assert pkg in active,active
  starts.append((pkg,round(time.monotonic()-t,2)))
  if 'BlockActivity' in active:break
 waitwin('BlockActivity',5)
 event('measured',spans=starts)
 t=see('08-exhausted','Лимит на сегодня исчерпан');event('limit',texts=texts(t))
 assert len(starts)==3 and 54<=starts[0][1]+starts[-1][1]<=68,starts
 back()
 profile('prayer',-75)
 start(A);waitwin('BlockActivity')
 t=see('09-real','Я совершил намаз');event('real',texts=texts(t))
 tap('Я совершил намаз')
 t=see('10-overlap','Лимит на сегодня исчерпан');event('overlap',texts=texts(t));showprefs('early-dismissal')
 assert any(k.startswith('prayed_') for k in prefs())
 reward()
 d=prefs()
 assert sum(int(v) for k,v in d.items() if k.startswith('bonus_'))==10
 shell('am','force-stop',P)
 start(P,True);time.sleep(4)
 start(A);time.sleep(6);waitwin(A);showprefs('after-process-kill')
 assert sum(int(v) for k,v in prefs().items() if k.startswith('bonus_'))==10
 # Simulate another active prayer with the earned ten minutes, without changing actual timing tables.
 profile('prayer',-100,bonus=10)
 start(B);waitwin('BlockActivity')
 t=see('16-bonus-prayer','Я совершил намаз');event('prayer-beats-bonus',texts=texts(t))
 back()
 profile('limit',demo=21)
 start(A);waitwin('BlockActivity')
 t=see('17-demo','Проверить блокировку')
 assert node(t,'Я совершил намаз') is None
 t=seeAfter('18-expiry','Лимит на сегодня исчерпан',25)
 showprefs('after-expiry')
 assert not any(k.startswith(('prayed_', 'lockoff_')) for k in prefs())
 back()
 permission('GET_USAGE_STATS','ignore')
 start(A);time.sleep(6);waitwin(A);screen('19-revoked')
 start(P,True);time.sleep(2);see('20-status','focus_setup')
 permission('GET_USAGE_STATS','allow')
 shell('input','keyevent',3);start(P,True);time.sleep(3)
 start(B);waitwin('BlockActivity');see('21-back','Лимит на сегодня исчерпан')
 back();start(C);time.sleep(5);waitwin(C)
def seeAfter(name,key,timeout):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  t=ui()
  if node(t,key) is not None:screen(name,t);return t
 raise RuntimeError([name,key,texts(t)])
def run():
 init()
 combined()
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
