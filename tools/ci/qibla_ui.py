"""Disposable AVD with real MapKit, no traffic to production, no camera or microphone."""
import os,traceback
from pathlib import Path
src=Path('tools/ci/clarity_journeys.py')
exec(compile(src.read_text().split('def label_at(')[0],str(src),'exec'))
profile=os.environ['SENSOR_PROFILE']
version=int(os.environ['VERSION_CODE'])
report={}
failures=[]
def texts(root):
 return [n.get('text') for n in root.iter('node') if n.get('text')]
def note(label,data):
 report[label]=data
 print('CHECK',label,json.dumps(data,ensure_ascii=False),flush=True)
 (OUT/'checks.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
def trial(label,func):
 try:note(label,func())
 except Exception as e:
  failures.append(label)
  (OUT/(label+'-err.txt')).write_text(traceback.format_exc())
  try:note(label,{'failed':str(e)[:250],'visible':texts(capture(label+'-unexpected'))[:15]})
  except Exception:note(label,{'failed':str(e)[:350]})
def profile_reset():
 shell('wm','size','1080x1920')
 shell('wm','density',DENSITY)
 shell('settings','put','system','font_scale','1.0')
 shell('settings','put','system','accelerometer_rotation',0)
 shell('settings','put','system','user_rotation',0)
 seed('dark')
def movie(name,length=45):
 return subprocess.Popen(['adb','shell','screenrecord','--size','540x960','--time-limit',str(length),'--bit-rate','900000','/sdcard/'+name+'.mp4'])
def finish(proc,name):
 if proc.poll() is None:subprocess.run(['adb','shell','pkill','-2','screenrecord'],timeout=8)
 proc.wait(timeout=10)
 adb('pull','/sdcard/'+name+'.mp4',OUT/(name+'.mp4'))
def compass():
 profile_reset()
 start('qibla')
 l=capture('compass-start')
 assert find_control(l,'qibla_compass') is not None
 labels=[texts(l)]
 sensors=shell('dumpsys','sensorservice')
 (OUT/'sensors-start.txt').write_text(sensors)
 sensor_names=[s.strip()[:160] for s in sensors.splitlines() if 'rotation_vector' in s][:5]
 print('SENSORS',sensor_names,'TEXT',labels[0])
 if profile=='standard':
  for n,m in enumerate(['-1:42:-20','1:42:-20','35:3:-20','0:0:0']):
   adb('emu','sensor','set','magnetic-field',m)
   time.sleep(1.3)
   labels.append(texts(capture('compass-'+str(n))))
  adb('emu','sensor','set','magnetic-field','0:42:-20')
 tap_control(russian('qibla_view_open'),'text')
 assert find_control(ui(),'qibla_view_scene') is not None
 result={'sensor_list':sensor_names,'labels':labels,'view':texts(capture('view-portrait'))}
 shell('settings','put','system','user_rotation',1)
 time.sleep(1.5)
 result['landscape']=texts(capture('view-landscape'))
 assert find_control(ui(),'qibla_view_scene') is not None
 tap_control(russian('qibla_view_close'),'text')
 assert find_control(ui(),'qibla_view_scene') is None
 shell('settings','put','system','user_rotation',0)
 time.sleep(1.2)
 tap_control(russian('qibla_view_open'),'text')
 shell('input','keyevent','KEYCODE_BACK')
 assert find_control(ui(),'qibla_view_scene') is None
 assert all('Кибла найдена' not in x for x in result['view']) if profile=='absent' else True
 return result
def sheet():
 profile_reset()
 start()
 tap_control('place_card_'+FULL_ID)
 prev=preview_geometry('preview',normal=True)
 root=ui()
 l,t,r,b=bounds(find_control(root,'place_details_sheet'))
 c=movie('expand-sheet')
 shell('input','swipe',(l+r)//2,t+55,(l+r)//2,max(65,t-490),480)
 time.sleep(.8)
 after=capture('after-drag')
 gesture=find_control(after,'place_details_scroll') is not None
 if not gesture:tap_control('place_details_expand')
 area=bounds(find_control(ui(),'place_details_scroll'))
 locate_control('place_details_reviews')
 bottom=capture('reviews')
 assert find_control(bottom,'place_details_close') is not None
 finish(c,'expand-sheet')
 tap_control('place_details_collapse')
 preview_geometry('collapsed')
 close_sheet()
 return {'preview':prev,'one_finger_expanded':gesture,'scroll_region':area,'reviews':True,'collapse':True,'close':True}
def gps():
 profile_reset()
 start()
 deny_location()
 root=capture('denied')
 assert find_control(root,russian('place_location_unavailable'),'text') is not None
 assert find_control(root,'places_search') is not None
 return texts(root)
def zoom():
 profile_reset()
 root=start()
 before=camera(root)
 l,t,r,b=bounds(find_control(root,'places_map'))
 x,y=(l+r)//2,(t+b)//2-115
 shell('input tap %d %d; input tap %d %d'%(x,y,x,y))
 time.sleep(1.5)
 after=camera(capture('zoom'))
 assert after[2]>before[2],(before,after)
 return [before,after]
def checks():
 adb('install','debug.apk')
 assert shell('getprop','ro.kernel.qemu').strip()=='1' and shell('run-as',PKG,'id').strip()
 shell('cmd','connectivity','airplane-mode','enable')
 shell('svc','wifi','disable')
 shell('svc','data','disable')
 assert shell('settings','get','global','airplane_mode_on').strip()=='1'
 assert shell('settings','get','global','wifi_on').strip()=='0'
 shell('cmd','locale','set-app-locales',PKG,'--user',0,'--locales','ru')
 summary=shell('dumpsys','package',PKG)
 assert 'versionCode='+str(version) in summary and 'android.permission.CAMERA' not in summary
 note('environment',dict(model=shell('getprop','ro.product.model').strip(),api=shell('getprop','ro.build.version.sdk').strip(),camera_permission=False,airplane=True,profile=profile,version=version))
 trial('compass',compass)
 profile_reset()
 if profile=='standard':
  trial('gesture',sheet)
  trial('location-denied',gps)
  trial('zoom',zoom)
  trial('pan-marker-and-page',map_gestures)
  trial('keyboard-empty',search_flow)
 else:
  trial('profiles',preview_profiles)
  trial('rotation',rotation_preview)
 crashes=adb('logcat','-d','-b','crash')
 if PKG in crashes:failures.append('app-crash')
 note('failures',failures)
 assert not failures,failures
checks()
