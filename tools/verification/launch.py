"""Use only launcher, visible Android controls, back, rotation, swipes and IME. No test hooks."""
import subprocess,time,sys,xml.etree.ElementTree as ET,re,traceback,json,pathlib,os,signal
from pathlib import Path
P='com.zikrtime.app'
folder=Path('checks')
folder.mkdir(exist_ok=True)
ev=[]
row=''
def adb(*args,timeout=45):
 return subprocess.check_output(['adb',*map(str,args)],timeout=timeout)
def sh(*args):return adb('shell',*args).decode().strip()
def event(action,**extra):
 q=dict(action=action,elapsed=round(time.monotonic()-init,2),**extra)
 ev.append(q)
 print(json.dumps(q,ensure_ascii=False),flush=True)
 (folder/'actions.json').write_text(json.dumps(ev,ensure_ascii=False,indent=1))
def snap(name,tree=None):
 (folder/(name+'.png')).write_bytes(adb('exec-out','screencap','-p'))
 if tree is not None:ET.ElementTree(tree).write(folder/(name+'.xml'),encoding='UTF-8')
 event('capture',screen=name)
def ui():
 time.sleep(.48)
 for i in range(4):
  try:
   data=adb('exec-out','uiautomator','dump','/dev/tty',timeout=14)
   return ET.fromstring(data[data.index(b'<?xml'):data.index(b'</hierarchy>')+12])
  except Exception:time.sleep(.6)
 raise RuntimeError('UI hierarchy unavailable')
def rect(n):return [int(x) for x in re.findall(r'-?\d+',n.get('bounds',''))]
def node(tree,key):
 for n in tree.iter('node'):
  if key=='Грозный' and n.get('class')=='android.widget.EditText':continue
  if (key in (n.get('resource-id'),n.get('text'),n.get('content-desc')) or key.startswith('~') and re.search(key[1:],n.get('text','')+' '+n.get('content-desc',''),re.I) or key=='$field' and n.get('class')=='android.widget.EditText'):
   x,y,b,d=rect(n)
   if b>x and d>y and d>0 and y<H and b>0 and x<W:return n
 return None
def swipe(up=True):
 start,end=(.66,.35) if up else (.35,.66)
 sh('input','swipe',W//2,int(H*start),W//2,int(H*end),520)
def find(key,scroll=0,attempt=2):
 for i in range(attempt+abs(scroll)):
  tree=ui()
  n=node(tree,key)
  if n is not None:
   if key.startswith(('home_','prayer_notification_settings')) and scroll and (rect(n)[1]+rect(n)[3])/2>H*.84:
    swipe(scroll>0)
    continue
   return tree,n
  if i>=attempt-1 and scroll:swipe(scroll>0)
 labels=[n.get('text') or n.get('resource-id') for n in tree.iter('node') if n.get('text') or n.get('resource-id')]
 raise RuntimeError(str((key,labels[:44])))
def click(n,key):
 x,y,b,d=rect(n);tx=(max(x,0)+min(b,W))//2;ty=(max(y,0)+min(d,H))//2
 if not (0<tx<W and 0<ty<H):raise ValueError((key,tx,ty))
 sh('input','tap',tx,ty);event('tap',key=key,x=tx,y=ty)
def tap(key,scroll=0,attempt=2):
 tree,n=find(key,scroll,attempt)
 click(n,key)
def see(name,key):
 tree,_=find(key,0,3)
 snap(name,tree)
 return tree
def back():sh('input','keyevent','4');event('back');time.sleep(.5)
def launcher():
 sh('input','keyevent',3);time.sleep(1.7)
 sh('input','swipe',W//2,int(H*.87),W//2,int(H*.13),490)
 time.sleep(1.3)
 try:
  tree,n=find('~^(Зикр[- ]?тайм|Zikr[ -]?Time)',4,2)
  snap('00-launcher',tree)
  if 'launcher' in n.get('package','') or 'nexuslauncher' in n.get('package',''):click(n,'launcher icon')
 except RuntimeError as err:event('launcher-list',diagnostic=str(err)[:160])
 time.sleep(2.6)
 if not any(n.get('package')==P for n in ui().iter('node')):
  event('launcher-fallback',actionName='android.intent.action.MAIN')
  sh('am','start','-W','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER','-p',P)
def unlock():sh('input','keyevent',82)
def api():return int(sh("getprop","ro.build.version.sdk"))
def run():
 global W,H
 W,H=map(int,sys.argv[1].split('x'))
 sh('wm','size',sys.argv[1]);time.sleep(1);sh('wm','density',sys.argv[2]);time.sleep(2)
 W,H=map(int,re.findall(r'(\d+)x(\d+)',sh('wm','size'))[-1])
 sh('settings','put','system','font_scale',sys.argv[3])
 sh('cmd','uimode','night',sys.argv[4])
 sh('settings','put','system','time_12_24','24')
 sh('settings','put','system','accelerometer_rotation',0)
 sh('settings','put','system','user_rotation',0)
 if int(sh('getprop','ro.build.version.sdk'))>=33:sh('cmd','locale','set-app-locales',P,'--user','0','--locales','ru')
 for radio in ['wifi','data']:
  for retry in range(3):
   try:sh('svc',radio,'disable');break
   except subprocess.CalledProcessError:
    event('radio-change-retry',radio=radio)
    time.sleep(2)
 event('route',data=sh('ip','route')[:240])
 if api()>=31: sh('cmd','connectivity','airplane-mode','enable')
 time.sleep(2)
 event('no-network',route=sh('ip','route')[:240],state=sh('settings','get','global','airplane_mode_on'))
 sh('settings','put','secure','location_mode',0)
 unlock();time.sleep(1.4)
 event('device',version=sh('getprop','ro.build.version.sdk'),size=sh('wm','size'),density=sh('wm','density'),font=sh('settings','get','system','font_scale'),dark=sys.argv[4],installed=[l.strip() for l in sh('dumpsys','package',P).splitlines() if 'versionCode=' in l or 'firstInstallTime=' in l][:3])
 launcher()
 see('01-welcome','onboarding_next')
 tap('onboarding_next')
 see('02-language','onboarding_step_1')
 if int(sh('getprop','ro.build.version.sdk'))<33:
  tap('~Русский',4)
  time.sleep(2.5)
  snap('02-russian',ui())
 tap('onboarding_next')
 see('03-city','onboarding_step_2')
 tap('$field',4)
 sh('input','text','Grozny')
 time.sleep(.75)
 snap('04-search',ui())
 if sys.argv[5]=='57' or api()==26:
  if 'mInputShown=true' in sh('dumpsys','input_method'):
   sh('input','keyevent',4)
   time.sleep(.8)
 for attempt in range(5):
  tr=ui()
  if node(tr,'onboarding_step_3') is not None:break
  if node(tr,'onboarding_step_2') is None:raise AssertionError('Expected city search')
  x=node(tr,'choose_city_grozny')
  event('target-bounds',attempt=attempt,position=rect(x) if x is not None else [],window=sh('dumpsys','window','windows').split('mCurrentFocus=')[-1][:115])
  snap('04-position-'+str(attempt),tr)
  if x is not None and rect(x)[1]<H*.925 and rect(x)[3]-rect(x)[1]>8:
   click(x,'choose_city_grozny')
  else:
   sh('input','swipe',W//2,int(H*.875),W//2,int(H*.50),450)
  time.sleep(1.0)
 see('05-selection','onboarding_step_3')
 tap('onboarding_next')
 see('06-permissions','onboarding_step_4')
 tap('onboarding_next')
 see('07-guide','guide_next');tap('guide_next');see('08-guide2','guide_back');tap('guide_back');tap('guide_skip')
 def package():
  out=sh('dumpsys','package',P)
  def match(p):
   r=re.search(p,out)
   assert r,p
   return r[1].strip()
  identity=dict(uid=match(r'(?:userId|appId)=(\d+)'),first=match(r'firstInstallTime=([^\r\n]+)'),version=match(r'versionCode=(\d+)'))
  event('identity',**identity)
  return identity
 def grozny(file):
  root=see(file,'home_change_city')
  s=' '.join((n.get('text','')+' '+n.get('content-desc','')) for n in root.iter('node'))
  assert 'грозн' in s.lower() or 'grozny' in s.lower(),s[:380]
  event('city',home=file,city='Грозный')
 def apphash(name):
  src=sh('pm','path',P).splitlines()[0].split(':',1)[1]
  import hashlib
  h=hashlib.sha256()
  with open(name,'rb') as f:
   for c in iter(lambda:f.read(1024*1024),b''):h.update(c)
  installed=sh('sha256sum',src).split()[0]
  event('apk-bytes',file=name,installed=installed,artifact=h.hexdigest())
  assert installed==h.hexdigest()
 def start_record(seq):
  return subprocess.Popen(['adb','shell','screenrecord','--size','540x960','--time-limit','44','--bit-rate','2000000','/sdcard/'+seq+'.mp4'])
 def finish_record(rec,seq):
  rec.wait(timeout=55)
  if rec.returncode==0:adb('pull','/sdcard/'+seq+'.mp4',str(folder/(seq+'.mp4')))
  else:event('screenrecord-limit',code=rec.returncode)
 try:
  grozny('09-home')
 except RuntimeError as err:
  if sys.argv[5]=='58' and node(ui(),'onboarding_next') is not None:
   raise
  raise
 initial=package()
 assert initial['version']==sys.argv[5]
 apphash('57.apk' if sys.argv[5]=='57' else '58.apk')
 if sys.argv[5]=='57':
  tap('home_prayer_journal',4)
  tap('journal_previous',3)
  tap('journal_FAJR',3)
  tap('journal_MADE_UP',3)
  see('10-saved-57','journal_state_FAJR_MADE_UP')
  back()
  sh('am','force-stop',P)
  launcher()
  grozny('11-restarted-57')
  tap('home_prayer_journal',4);tap('journal_previous',3)
  see('12-confirmed-before-upgrade','journal_state_FAJR_MADE_UP')
  back()
  rec=start_record('upgrade')
  message=adb('install','-r','58.apk',timeout=120).decode()
  assert 'Success' in message,message
  event('upgrade-installed',out=message[:105])
  live=package()
  assert live['version']=='58'
  assert live['first']==initial['first'] and live['uid']==initial['uid']
  apphash('58.apk')
  launcher()
  grozny('13-upgrade-58')
  tap('home_prayer_journal',4);tap('journal_previous',3)
  see('14-preserved-after-upgrade','journal_state_FAJR_MADE_UP')
  back()
  event('upgrade-verified',same_uid=True,same_install_time=True,persisted_user_mark=True,onboarding_repeated=False)
  finish_record(rec,'upgrade')
 rec=start_record('daily')
 def top():
  for n in range(6):
   tr=ui()
   if node(tr,'home_change_city') is not None:return
   swipe(False)
  raise AssertionError('top of home not found')
 top()
 tap('home_set_limits',7)
 tr=ui()
 if node(tr,'home_set_limits') is not None:tr=ui()
 snap('15-limits',tr)
 assert node(tr,'home_set_limits') is None
 assert any('лимит' in (v.get('text','')+' '+v.get('content-desc','')).lower() or 'limit' in v.get('resource-id','').lower() for v in tr.iter('node'))
 tabs=[v for v in tr.iter('node') if (v.get('text') or v.get('content-desc','')).lower() in ('намаз','главная','prayer','prayers') and rect(v)[1]>H*.55]
 if not tabs:raise RuntimeError('No prayer tab on limits screen '+str([n.get('text') for n in tr.iter('node') if n.get('text')][-12:]))
 click(tabs[-1],'Намаз')
 top()
 tap('home_quran_listen',4)
 see('16-audio','audio_screen')
 back();top()
 tap('home_quran_open',4)
 see('17-index','quran_index_list')
 tap('quran_surah_1',6)
 see('18-first-sura','quran_tools')
 back()
 if node(ui(),'quran_index_list') is not None:back()
 top()
 finish_record(rec,'daily')
 tap('prayer_notification_settings',9,1)
 find('city_schedule_card',2,2)
 snap('19-schedule',ui())
 tap('prayer_change_source',6)
 find('prayer_calculation_mode',4)
 snap('20-choose-source',ui())
 tap('prayer_calculation_mode')
 find('prayer_regional_mode',-5)
 tap('prayer_regional_mode',-3)
 back();back()
 sh('am','force-stop',P)
 launcher()
 grozny('21-relaunch')
 if sys.argv[5]=='57':
  tap('home_prayer_journal',4);tap('journal_previous',3)
  see('22-persisted','journal_state_FAJR_MADE_UP')
  back()
 sh('input','keyevent',3)
 time.sleep(1)
 for stack in [sh('logcat','-b','crash','-d'),sh('logcat','-b','events','-d')]:
  assert not any(('am_crash' in l or 'am_anr' in l or 'Process: '+P in l) and P in l for l in stack.splitlines()),'fatal event'
 event('complete',ordinary=True,upgrade=sys.argv[5]=='57',version=58,api=api())

init=time.monotonic()
try:
 run()
except Exception as e:
 traceback.print_exc()
 event('failure',why=str(e)[:1000])
 try:snap('failure',ui())
 except Exception:snap('failure')
 sys.exit(1)
finally:
 (folder/'frames.txt').write_text(sh('dumpsys','gfxinfo',P))
 (folder/'crashes.txt').write_text(sh('logcat','-b','crash','-d'))
