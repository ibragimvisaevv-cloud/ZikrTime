"""Real launcher and in-app controls. Disposable test profile only."""
exec(compile(open("tools/ci/widgets_launcher.py").read().split("shell('pm','clear',PKG)")[0],'ui','exec'))
import traceback,shutil
audit=Path("checks")
audit.mkdir(exist_ok=True)
init=time.monotonic()
history=[]
def event(action,**extra):
 row=dict(action=action,elapsed=round(time.monotonic()-init,2),**extra)
 history.append(row)
 (audit/"actions.json").write_text(json.dumps(history,ensure_ascii=False,indent=2))
 print(json.dumps(row,ensure_ascii=False),flush=True)
def verify(label,expected,actual):
 event("assert",test=label,expected=expected,actual=actual,ok=expected==actual)
def snap(name):
 with (audit/(name+'.png')).open("wb") as f:
  subprocess.run(['adb','exec-out','screencap','-p'],stdout=f,timeout=22,check=True)
 root=ui()
 (audit/(name+'.xml')).write_bytes(ET.tostring(root,encoding='utf-8'))
 event("capture",screen=name)
 return root
def click(n):
 assert n is not None
 x,y,b,d=map(int,re.findall(r'\d+',n.get("bounds")))
 assert 0<=(x+b)//2<1080 and 0<=(y+d)//2<1920
 shell("input","tap",(x+b)//2,(y+d)//2)
 event("tap",label=n.get("resource-id") or n.get("content-desc") or n.get("text"),point=[(x+b)//2,(y+d)//2])
 time.sleep(1.3)
def find(key,title=None,scroll=False):
 for i in range(5):
  tree=ui()
  n=find_control(tree,key)
  if n is None and title:
   n=find_control(tree,title,"text")
   if n is None:n=find_control(tree,title,"content-desc")
  if n is not None:return n
  if scroll and i>=1:shell("input","swipe",485,1320,488,770,400)
  time.sleep(.65)
 raise RuntimeError("Missing "+key)
def open_app(screen):
 shell('am','start','-S','-W','-n',PKG+'/.MainActivity','--es','qa_screen',screen,'--es','qa_lang','ru','--ez','qa_onboarded','true')
 time.sleep(4)
def show_widget(tag):
 show_provider("TasbihWidget")
 time.sleep(1)
 root=snap(tag)
 item=find_control(root,'w_count')
 if item is None:raise AssertionError('No real widget control')
 return item
def setting():
 click(find("tasbih_settings","Открыть настройки"))
 time.sleep(.7)
def roundtrip(target):
 tag=str(target)
 put_pref('tasbih_count','int',str(target-1))
 put_pref('tasbih_target','int',tag)
 probe('refresh','TasbihWidget')
 button=show_widget('11-start-'+tag)
 verify("launcher_initial_"+tag,str(target-1),button.get("text"))
 click(button)
 time.sleep(1)
 capture_widget=snap("12-complete-"+tag)
 verify("completed_widget_"+tag,tag,find_control(capture_widget,"w_count").get("text"))
 verify("completed_saved_"+tag,target,int(prefs().get('tasbih_count','0')))
 open_app("tasbih")
 scene=snap("13-scene-"+tag)
 setting()
 report=find("tasbih_total_value",scroll=True)
 snap("14-total-"+tag)
 verify("widget_to_screen_"+tag,True,tag in report.get("text",""))
 click(find("tasbih_reset","Сбросить",True))
 click(find("tasbih_reset_cancel","Отмена"))
 verify("reset_cancel_"+tag,target,int(prefs().get('tasbih_count','0')))
 setting()
 click(find("tasbih_reset","Сбросить",True))
 click(find("tasbih_reset_confirm","Сбросить"))
 time.sleep(1)
 verify("reset_saved_"+tag,0,int(prefs().get('tasbih_count','0')))
 button=show_widget("15-reset-"+tag)
 verify("screen_to_widget_"+tag,"0",button.get("text"))
 open_app("tasbih")
 find("tasbih_settings","Открыть настройки")
 shell("input","tap",350,1050)
 time.sleep(1.5)
 verify("screen_step_"+tag,1,int(prefs().get('tasbih_count','0')))
 button=show_widget("16-one-"+tag)
 verify("screen_increment_on_widget_"+tag,"1",button.get("text"))
 click(find_control(ui(),"w_reset"))
 time.sleep(1)
 verify("widget_reset_saved_"+tag,0,int(prefs().get('tasbih_count','0')))
try:
 shell("svc","wifi","disable")
 shell("svc","data","disable")
 shell("wm","size","1080x1920")
 shell("wm","density",420)
 shell('settings','put','secure','immersive_mode_confirmations','confirmed')
 shell("input","keyevent",82)
 time.sleep(1.2)
 event("device",version=shell('getprop','ro.build.version.sdk').strip(),screen=[1080,1920],density=420)
 open_app("home")
 pin("TasbihWidget")
 for target in [33,99]:
  try:roundtrip(target)
  except Exception as e:
   traceback.print_exc()
   event("error_trial",target=target,error=str(e))
   snap("trial-error-"+str(target))
   shell('input','keyevent','KEYCODE_HOME')
 if any(x['action']=='error_trial' or x.get("ok")==False for x in history):raise AssertionError('At least one round-trip unsuccessful.')
except Exception as e:
 traceback.print_exc()
 event('failure',why=str(e))
 snap('failure')
 sys.exit(1)
finally:
 (audit/'crashes.txt').write_text(shell('logcat','-b','crash','-d'))
 (audit/'host.txt').write_text(shell("dumpsys","appwidget"))
