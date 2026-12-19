from common import *
def grant(op):
 t,row=find('permission_grant',7)
 x,y,b,d=bounds(row)
 if d-y<45 or y>H*.88:
  shell('input','swipe',W//2,int(H*.7),W//2,int(H*.46),510)
  t,row=find('permission_grant',3)
 screen('native-'+op+'-explanation',t)
 click(row,op+'-open-settings')
 waitwin('com.android.settings')
 t=ui();screen('native-'+op+'-start',t);event('android-settings',op=op,texts=texts(t)[:32],window=fg())
 if node(t,'android.widget.Switch') is None or any('Activity' in v and 'Settings$' in v for v in [fg()]):
  t,app=find('~^(Зикр[- ]?тайм|Zikr[ -]?Time)',13)
  assert app.get('package')=='com.android.settings' and 'settings' in fg(),app.attrib
  screen('native-'+op+'-listing',t)
  click(app,op+'-choose-app')
  time.sleep(2)
 t=ui();screen('native-'+op+'-details',t)
 event('android-settings-detail',op=op,texts=texts(t)[:20],window=fg())
 assert any(re.match('^(Зикр[- ]?тайм|Zikr[ -]?Time)',s,re.I) for s in texts(t)),texts(t)
 switches=[n for n in t.iter('node') if n.get('package')=='com.android.settings' and n.get('checkable')=='true' and n.get('enabled')=='true' and n.get('checked')=='false']
 assert len(switches)==1,[n.attrib for n in switches]
 click(switches[0],op+'-toggle')
 time.sleep(1.5)
 t=ui();screen('native-'+op+'-result',t)
 after=shell('cmd','appops','get',P,op)
 event('user-grant',op=op,verified=after)
 assert 'allow' in after,after
 for i in range(5):
  if P in fg():break
  assert 'com.android.settings' in fg()
  back();time.sleep(.7)
 waitwin(P)
 t=ui();screen('native-'+op+'-return',t)
def native():
 t=ui()
 if node(t,'permission_grant') is None:tap('focus_setup',-5)
 grant('GET_USAGE_STATS')
 grant('SYSTEM_ALERT_WINDOW')
 tap('focus_permissions_done',8)
 section('05-enabled')
def run():
 prepare()
 if mode=='overlay':native()
 else:grant_standard()
 demo()
 if mode=='a11y':
  only_a11y()
  for i in range(2):
   time.sleep(3)
   service_report('probe-'+str(i)+'-before')
   screen('probe-'+str(i)+'-before')
   p=subprocess.Popen(['adb','exec-out','uiautomator','dump','/dev/tty'],stdout=subprocess.PIPE)
   time.sleep(1.2)
   service_report('probe-'+str(i)+'-during')
   screen('probe-'+str(i)+'-during')
   xml=p.communicate(timeout=10)[0]
   (out/('probe-'+str(i)+'.xml')).write_bytes(xml)
   time.sleep(3)
   service_report('probe-'+str(i)+'-after')
   screen('probe-'+str(i)+'-after')
 else:
  section('service-visual')
  tap('focus_permissions_open',5) if node(ui(),'focus_permissions_open') is not None else tap('focus_settings_open',4)
  if node(ui(),'focus_accessibility_disclosure') is None:tap('focus_permissions_open',4)
  tap('focus_accessibility_disclosure',6)
  t=ui();screen('disclosure',t);event('disclosure',labels=texts(t)[:12])
  assert 'BlockerService' not in shell('settings','get','secure','enabled_accessibility_services')
  back()
  assert 'BlockerService' not in shell('settings','get','secure','enabled_accessibility_services')
 event('complete',tested=mode)

guarded(run)
