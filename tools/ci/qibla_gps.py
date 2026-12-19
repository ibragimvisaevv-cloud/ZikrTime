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
 if profile=='standard':
  adb('emu','sensor','set','acceleration','0:0:9.8066')
  adb('emu','sensor','set','magnetic-field','5:42:-20')
  print('SENSOR-INITIAL',adb('emu','sensor','get','acceleration').strip())
 start('qibla')
 l=capture('compass-start')
 assert find_control(l,'qibla_compass') is not None
 labels=[texts(l)]
 sensors=shell('dumpsys','sensorservice')
 (OUT/'sensors-start.txt').write_text(sensors)
 sensor_names=[s.strip()[:160] for s in sensors.splitlines() if 'rotation_vector' in s][:5]
 print('SENSORS',sensor_names,'TEXT',labels[0])
 if profile=='standard':
  for n,m in enumerate(['7:42:-20','5:42:-20','35:3:-20','0:0:0']):
   adb('emu','sensor','set','magnetic-field',m)
   time.sleep(1.3)
   labels.append(texts(capture('compass-'+str(n))))
  adb('emu','sensor','set','magnetic-field','0:42:-20')
  adb('emu','sensor','set','acceleration','0:9.8066:0')
  time.sleep(2.0)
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
 if profile=='absent':
  assert not sensor_names and '195°' in ' '.join(labels[0])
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
 assert gesture, 'Header swipe did not expand details'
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
legacy_seed=seed
def seed(theme):
 # Override only synthetic seed timestamps. Offline fixtures must be valid at the device time.
 legacy_seed(theme)
 root=prefs_tree()
 stamp=shell('date','+%s').strip()+'000'
 for node in root:
  if node.get('name') in ('places_at','reviews_at'):node.text=stamp
 write_tree(root)

def extra_seed():
 profile_reset()
 root=prefs_tree()
 for node in root:
  if node.get("name")=='places_json':
   data=json.loads(node.text)
   samples=json.loads(Path('shop-bot/places/berkat_yurt_verified_2026-11-07.json').read_text())['places']
   sample=[{k:p[k] for k in ('id','name','kind','lat','lon','address','source_details')} for p in samples]
   sample.append(dict(id='osmw1300587065',kind='mosque',lat=43.247785,lon=45.912997,name='Мескер-Эвлар доккха маьждиг',src='osm',source_url='https://www.openstreetmap.org/way/1300587065'))
   sample.append(dict(id='qa_room',kind='room',name='QA ROOM',lat=43.32,lon=45.84))
   sample.append(dict(id='qa_overlap',kind='room',name='QA SAME POSITION',lat=43.247785,lon=45.912997))
   sample.append(dict(id='qa_overlap',kind='room',name='QA REPEATED IDENTIFIER',lat=43.2,lon=45.8))
   data['places']=sample
   node.text=json.dumps(data,ensure_ascii=False)
 write_tree(root)

def type_query(text):
 tap_control('places_search')
 shell('input','text',text)
 time.sleep(.65)
 shell('input','keyevent','KEYCODE_BACK')
 time.sleep(.4)

def rural():
 extra_seed()
 start()
 type_query('Berkat%sYurt')
 tap_control('place_card_'+EMPTY_ID)
 tap_control('place_details_expand')
 locate_control(russian('places_open_source'),'text')
 ref=capture('source-action')
 assert any('Яндекс Карты' in t for t in texts(ref))
 assert not any('https://yandex.ru' in t for t in texts(ref))
 close_sheet()
 extra_seed()
 start()
 type_query('Mesker-Yurt')
 tap_control('mesker_index')
 capture('street-directory-expanded')
 for n in range(10):
  directory=ui()
  if any(t.startswith('Аргунская') for t in texts(directory)):break
  shell('input','swipe',210,1470,210,1170,500)
 direct=capture('street-directory')
 assert any(t.startswith('Аргунская') for t in texts(direct)),texts(direct)
 return dict(berkat_name_query=True,mesker_alias=True,source_action=True,municipal_streets=True,external_actions=0)

def filters():
 extra_seed()
 start()
 type_query('Berkat')
 tap_control('places_clear')
 # Search focus may reopen the keyboard after the clear button was tapped.
 if 'mInputShown=true' in shell('dumpsys','input_method'):
  shell('input','keyevent','KEYCODE_BACK')
 locate_control('places_search')
 top=capture('query-empty')
 assert not any(t=='Berkat' for t in texts(top))
 # On narrow phones the trailing categories can be off-screen.
 lbl=russian('places_all')
 n=locate_control(lbl,'text');l,t,r,b=bounds(n)
 shell('input','swipe',870,(t+b)//2,130,(t+b)//2,500)
 tap_control(russian('places_rooms'),'text')
 locate_control('place_card_qa_room')
 room=capture('room-filter')
 assert not any(t=='Мечеть' for t in texts(room))
 for n in range(12):
  current=ui()
  group=find_control(current,russian('places_mosques'),'text')
  if group is not None:
   l,t,r,b=uncovered_bounds(current,group)
   if b-t>=45 and r-l>=36:break
  shell('input','swipe',225,920,225,1470,570)
 else: raise AssertionError(('category must return after list scroll',texts(current)))
 tap_control(russian('places_mosques'),'text')
 locate_control('place_card_'+EMPTY_ID)
 assert find_control(ui(),'place_card_qa_room') is None
 return dict(clear=True,rooms=True,mosques=True)

def overlap():
 extra_seed()
 start()
 tap_control('place_card_osmw1300587065')
 tap_control('place_details_expand')
 tap_control('place_link_qa_overlap')
 second=capture('linked-place')
 assert 'QA SAME POSITION' in texts(second)
 assert 'QA REPEATED IDENTIFIER' not in texts(second)
 close_sheet()
 return dict(second_id_reachable=True,identical_id_skipped=True)

def atagi():
 extra_seed()
 start()
 type_query("Novye%sAtagi")
 tap_control("place_card_extra_wdQ97441035")
 p=capture("atagi-reference")
 assert any("Новоатагинская" in t for t in texts(p))
 tap_control("place_details_expand")
 locate_control(russian("places_open_source"),"text")
 root=capture("atagi-source")
 assert any("Wikidata" in t for t in texts(root)),texts(root)
 assert find_control(root,"place_details_reviews") is None
 close_sheet()
 return dict(separate_wikidata_suggestion=True,no_server_actions=True)

def compact_gesture():
 profile_reset()
 start()
 tap_control("place_card_"+EMPTY_ID)
 root=ui()
 l,t,r,b=bounds(find_control(root,"place_preview_scroll"))
 shell("input","swipe",(l+r)//2,(t+b)//2,(l+r)//2,t-370,500)
 expanded=capture("preview-pull-body")
 assert find_control(expanded,"place_details_scroll") is not None,("preview drag",texts(expanded))
 l,t,r,b=bounds(find_control(expanded,"place_sheet_handle"))
 shell("input","swipe",(l+r)//2,(t+b)//2,(l+r)//2,b+330,500)
 collapsed=capture("preview-pull-collapse")
 assert find_control(collapsed,"place_preview_scroll") is not None,("handle down",texts(collapsed))
 close_sheet(back=True)
 return dict(preview_one_finger=True,handle_collapse=True,back=True)

def small_compass():
 profile_reset()
 shell("wm","size","960x1920")
 shell("settings","put","system","font_scale","1.5")
 start("qibla")
 original=capture("small-compass")
 locate_control(russian("qibla_view_open"),"text")
 tap_control(russian("qibla_view_open"),"text")
 assert find_control(capture("small-virtual"),"qibla_view_scene") is not None
 tap_control(russian("qibla_view_close"),"text")
 return dict(labels=texts(original),font_scale=1.5,width_dp=320,view_closed=True)

def restore_pan():
 profile_reset()
 root=start()
 l,t,r,b=bounds(find_control(root,"places_map"))
 shell('input','swipe',(l+r)//2,t+160,(l+r)//2,b-160,800)
 time.sleep(1.0)
 after=camera(ui())
 tap_control(russian("place_hide_map"),"text")
 assert find_control(ui(),'places_map') is None
 tap_control(russian("place_show_map"),"text")
 for _ in range(5):
  root=ui()
  if find_control(root,"places_map") is not None:
   try:
    restored=camera(root)
    break
   except AssertionError: pass
  shell("input","swipe",420,490,420,1350,400)
 else: raise AssertionError('Cannot find restored map')
 assert all(abs(a-b)<.00001 for a,b in zip(after,restored)),(after,restored)
 return dict(before=after,restored=restored)

def disabled_gps():
 extra_seed()
 shell('cmd','location','set-location-enabled','false')
 shell('pm','grant',PKG,'android.permission.ACCESS_COARSE_LOCATION')
 shell('pm','grant',PKG,'android.permission.ACCESS_FINE_LOCATION')
 start('places')
 root=capture('permission-granted-gps-off')
 assert find_control(root,russian('place_location_unavailable'),'text') is not None, texts(root)
 assert find_control(root,russian('places_where_am_i'),'content-desc') is not None
 return dict(fallback_city=True,retry_visible=True)

def synthetic_gps():
 import threading
 extra_seed()
 shell('cmd','location','set-location-enabled','true')
 shell('pm','grant',PKG,'android.permission.ACCESS_COARSE_LOCATION')
 shell('pm','grant',PKG,'android.permission.ACCESS_FINE_LOCATION')
 def feed():
  for i in range(20):
   if done.is_set():break
   adb('emu','geo','fix','45.912997','43.247785','0','8')
   time.sleep(.8)
 done=threading.Event()
 worker=threading.Thread(target=feed)
 worker.start()
 try:
  start('places')
  for n in range(8):
   root=ui()
   if find_control(root,russian('places_near_you'),'text') is not None:
    pos=camera(root)
    if abs(pos[0]-43.247785)<.001 and abs(pos[1]-45.912997)<.001:break
   time.sleep(.8)
  else:raise AssertionError(('Synthetic map did not settle',texts(root),camera(root)))
  capture('permission-accepted-position')
  assert find_control(root,russian('place_location_unavailable'),'text') is None
  assert abs(pos[2]-13.5)<.2,pos
  return dict(camera=pos,expected=[43.247785,45.912997],city_before='Беркат-Юрт',selection_after=prefs()['city'])
 finally:
  done.set()
  worker.join()
  shell('pm','revoke',PKG,'android.permission.ACCESS_FINE_LOCATION')
  shell('pm','revoke',PKG,'android.permission.ACCESS_COARSE_LOCATION')
def checks():
 adb('install','debug.apk')
 assert shell('getprop','ro.kernel.qemu').strip()=='1' and shell('run-as',PKG,'id').strip()
 shell('settings','put','global','http_proxy','127.0.0.1:9')
 shell('cmd','connectivity','airplane-mode','enable')
 shell('svc','wifi','disable')
 shell('svc','data','disable')
 assert shell('settings','get','global','airplane_mode_on').strip()=='1'
 assert shell('settings','get','global','wifi_on').strip()=='0'
 shell('cmd','locale','set-app-locales',PKG,'--user',0,'--locales','ru')
 summary=shell('dumpsys','package',PKG)
 assert 'versionCode='+str(version) in summary and 'android.permission.CAMERA' not in summary
 note('environment',dict(model=shell('getprop','ro.product.model').strip(),api=shell('getprop','ro.build.version.sdk').strip(),camera_permission=False,airplane=True,profile=profile,version=version))
 trial('gps-off',disabled_gps)
 trial('gps-fix',synthetic_gps)
 crashes=adb('logcat','-d','-b','crash')
 if PKG in crashes:failures.append('app-crash')
 note('failures',failures)
 assert not failures,failures
checks()
