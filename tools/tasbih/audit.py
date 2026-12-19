"""Use only launcher, visible Android controls, back, rotation, swipes and IME. No test hooks."""
import shutil,subprocess,time,sys,xml.etree.ElementTree as ET,re,traceback,json,pathlib,os,signal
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
  if n is not None:return tree,n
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
 sh('input','keyevent',3);time.sleep(1.3)
 sh('input','swipe',W//2,int(H*.87),W//2,int(H*.13),490)
 tap('~^(Зикр[- ]?тайм|Zikr[ -]?Time)',4,2)
def unlock():sh('input','keyevent',82)
def launchFresh():
 global W,H
 W,H=map(int,sys.argv[1].split('x'))
 sh('wm','size',sys.argv[1]);sh('wm','density',sys.argv[2])
 W,H=map(int,re.findall(r'(\d+)x(\d+)',sh('wm','size'))[-1])
 sh('settings','put','system','font_scale',sys.argv[3])
 sh('cmd','uimode','night',sys.argv[4])
 sh('settings','put','system','time_12_24','24')
 sh('settings','put','system','accelerometer_rotation',0)
 sh('settings','put','system','user_rotation',0)
 sh('cmd','locale','set-app-locales',P,'--user','0','--locales','ru')
 sh('svc','wifi','disable');sh('svc','data','disable')
 sh('settings','put','secure','location_mode',0)
 unlock();time.sleep(1.4)
 event('device',version=sh('getprop','ro.build.version.sdk'),size=sh('wm','size'),density=sh('wm','density'),font=sh('settings','get','system','font_scale'),dark=sys.argv[4],installed=[l.strip() for l in sh('dumpsys','package',P).splitlines() if 'versionCode=' in l or 'firstInstallTime=' in l][:3])
 launcher()
 see('01-welcome','onboarding_next')
 tap('onboarding_next')
 see('02-language','onboarding_step_1')
 tap('onboarding_next')
 see('03-city','onboarding_step_2')
 tap('$field',4)
 sh('input','text','Grozny')
 time.sleep(.75)
 snap('04-search',ui())
 sh('input','keyevent',4)
 tap('Грозный',5)
 see('05-selection','onboarding_step_3')
 tap('onboarding_next')
 see('06-ready','onboarding_step_4')
 tap('onboarding_next')
 see('07-guide','guide_next');tap('guide_next');see('08-guide2','guide_back');tap('guide_back');tap('guide_skip')
 see('09-home','home_change_city')

 enter()

import websocket,urllib.request,threading,hashlib,base64,io,zipfile
def connect_scene():
    deadline = time.monotonic() + 45
    last = None
    while time.monotonic() < deadline:
        try:
            pid = sh('pidof', P).strip().split()[0]
            adb('forward', 'tcp:19222', 'localabstract:webview_devtools_remote_' + pid)
            with urllib.request.urlopen('http://127.0.0.1:19222/json/list', timeout=3) as response:
                targets = json.load(response)
            page = next(t for t in targets if 'tasbih/scene.html' in t.get('url', ''))
            return websocket.create_connection(page['webSocketDebuggerUrl'], suppress_origin=True, timeout=6)
        except (OSError, ValueError, StopIteration, IndexError, subprocess.SubprocessError,
                websocket.WebSocketException) as exc:
            last = exc
            time.sleep(.3)
    raise RuntimeError('The installed debug WebView did not expose the tasbih scene') from last


def read_js(socket, expression, await_promise=False):
    socket.send(json.dumps({'id': 1, 'method': 'Runtime.evaluate',
                            'params': {'expression': expression, 'returnByValue': True, 'awaitPromise': await_promise}}))
    while True:
        response = json.loads(socket.recv())
        if response.get('id') == 1:
            return response['result']['result'].get('value')



def enter():
 tree,btn=find('~^Тасбих',15,1)
 if rect(btn)[1] > H*.80:
  swipe()
  tree,btn=find('~^Тасбих',-3,2)
 snap('10-home-tasbih',tree)
 entering='media' in sys.argv
 if entering:movie=record('arrival',10);time.sleep(.45)
 click(btn,'Тасбих')
 tree,_=find('tasbih_settings',0,4)
 prompt=node(tree,'Got it')
 if prompt is not None and any(n.get('resource-id','').endswith('immersive_cling_icon') for n in tree.iter('node')):click(prompt,'fullscreen')
 global page
 page=connect_scene()
 for _ in range(50):
  if read_js(page,"document.body.dataset.entry")=='ready':break
  time.sleep(.15)
 snap('11-scene',ui())
 if entering:
  retrieve(movie,'arrival')
  dark=longest_blank_interval(folder/'arrival.mp4')
  event('arrival',blank=dark)
 event('ready',scene=read_js(page,"[innerWidth,innerHeight,document.body.dataset.entry,document.getElementById('goal').innerText]"))

def counter():
 return int(read_js(page,"document.getElementById('count').innerText"))
def prefs():
 for _ in range(36):
  try:
   rows=ET.fromstring(adb('exec-out','run-as',P,'cat','shared_prefs/zikrtime.xml'))
   return {x.get('name'):x.get('value') for x in rows if x.get('name','').startswith('tasbih') or x.get('name')=='personal_progress_enabled'}
  except ET.ParseError:time.sleep(.12)
 raise ValueError('incomplete prefs')
def value():
 return int(prefs().get('tasbih_count',0))
def check(name,expected,actual,strict=True):
 event('assert',test=name,expected=expected,actual=actual,ok=expected==actual)
 if expected!=actual and strict:failures.append(name)
def send(n=1,mode='tap',gap=18):
 focus=next((x for x in sh('dumpsys','window').splitlines() if 'mCurrentFocus=Window{' in x),'')
 if P+'/' not in focus:raise AssertionError(('Window changed before contacts',focus))
 r=sh('am','instrument','-w','-e','mode',mode,'-e','count',n,'-e','gap',gap,'com.zikrtime.audit.taps/.TapRunner')
 if 'sent='+str(n)+' ' not in r:raise RuntimeError('Instrumentation failure: '+r)
 event('input',mode=mode,n=n,gap=gap,device_ms=int(re.search(r'duration=(\d+)',r).group(1)))
def compare(label,expected):
 before=value()
 if callable(expected[0]):expected[0]()
 else:sh('input',*expected[0])
 time.sleep(.9)
 check('gesture:'+label,expected[1],value()-before)
 check('display:'+label,value(),counter())
def reset(cancel=False):
 tap('tasbih_settings')
 time.sleep(.6)
 tap('tasbih_reset',6)
 tap('tasbih_reset_cancel' if cancel else 'tasbih_reset_confirm')
 time.sleep(1)
def choose(id):
 pos=read_js(page,"(()=>{const e=document.getElementById('"+id+"'),b=e.getBoundingClientRect();return [Math.round((b.x+b.width/2)*devicePixelRatio),Math.round((b.y+b.height/2)*devicePixelRatio)]})()")
 sh('input','tap',*pos)
 event('choose',id=id,point=pos)
 time.sleep(.7)
def record(name,duration):
 return subprocess.Popen(['adb','shell','screenrecord','--bit-rate','3300000','--time-limit',str(duration),'/sdcard/'+name+'.mp4'])
def retrieve(recording,name):
 recording.wait(timeout=45)
 adb('pull','/sdcard/'+name+'.mp4',folder/(name+'.mp4'))
def mixed():
 check('fresh',0,value())
 recording=record('gesture',23)
 time.sleep(.65)
 hold=subprocess.Popen(['adb','shell','input','swipe','360','725','360','725','1750'])
 time.sleep(.75)
 check('holding',0,value())
 hold.wait(timeout=8)
 time.sleep(.8)
 check('released',1,value())
 tests=[
 ('top_edge',('tap',360,38),1),
 ('left_edge',('tap',15,730),1),
 ('planet',('tap',346,1175),1),
 ('stroke',('swipe',343,650,343,1120,485),1),
 ('fast',('swipe',340,125,326,1135,65),1),
 ('up',('swipe',350,740,353,490,260),0),
 ('horizontal',('swipe',120,740,570,740,126),0),
 ('two_fingers',lambda:send(mode='multi'),1),
 ('cancel',lambda:send(mode='cancel'),0),
 ('cross_then_return',lambda:send(mode='reverse'),0),
 ('diagonal_side',lambda:send(mode='side'),0),
 ]
 for label,a,d in tests:
  compare(label,(a,d))
 retrieve(recording,'gesture')
 before=value()
 choose('count')
 see('12-quick','tasbih_quick_done')
 tap('tasbih_target_33',3)
 tap('tasbih_quick_done',2)
 time.sleep(.65)
 check('dial_opens_no_count',before,value())
 if 'preview' in sys.argv:preview_cancel()
 reset(True)
 check('reset_cancelled',before,value())
 reset()
 check('reset_confirmed',0,value())
 choose('transcription')
 tap('tasbih_phrase_1',2)
 tap('tasbih_quick_done',2)
 time.sleep(1)
 check('phrase',1,int(prefs().get('tasbih_phrase',0)))
 snap('13-phrase')
 tap('tasbih_settings')
 see('14-settings','tasbih_sound')
 tap('tasbih_sound')
 time.sleep(.5)
 check('mute','false',prefs().get('tasbih_bead_sound','true'))
 back()
 time.sleep(.6)
def burst():
 recording=None
 time.sleep(.7)
 send(33,gap=78)
 t=time.monotonic()
 samples=[]
 for _ in range(90):
  displayed=counter()
  actual=value()
  samples.append([round(time.monotonic()-t,3),displayed,actual])
  if samples[-1][0]>7:break
  time.sleep(.065)
 event('after_release',samples=samples)
 check('afterburst_under_0.65s',33,next((d for t,d,n in samples if t>.5),-1))
 check('burst_33',33,value())
 check('burst_33_visible',33,counter())
 check('completed_aria',True,bool(read_js(page,"document.getElementById('beads').getAttribute('aria-label').includes('33 / 33')")))
 snap('15-target33')
 if recording:retrieve(recording,'rapid')
 choose('arabic')
 tap('tasbih_target_99',3)
 tap('tasbih_quick_done',3)
 time.sleep(.7)
 send(66,gap=78)
 time.sleep(.8)
 check('burst_99',99,value())
 for _ in range(110):
  if counter()==99:break
  time.sleep(.12)
 check('burst_99_visible',99,counter())
 snap('16-target99')
 choose('count')
 tap('tasbih_target_0',3)
 tap('tasbih_quick_done',3)
 time.sleep(.6)
 reset()
def thousand():
 state=prefs()
 daily=lambda s:sum(int(v) for k,v in s.items() if k.startswith('tasbih_day_'))
 initial=daily(state)
 check('thousand_origin',0,value())
 sh('dumpsys','gfxinfo',P,'reset')
 for group in range(10):
  send(100,gap=64)
  time.sleep(.6)
  expected=(group+1)*100
  check('thousand_'+str(expected),expected,value())
  event('sample',stored=value(),shown=counter())
  check('visible_'+str(expected),expected,counter())
 time.sleep(.65)
 check('rapid_visible_end',1000,counter())
 for i in range(120):
  if counter()==1000:break
  time.sleep(.2)
 check('thousand_settled',1000,counter())
 check('thousand_stable',1000,value())
 if prefs().get('personal_progress_enabled','true')!='false':
  check('daily',1000,daily(prefs())-initial)
 snap('17-thousand')
 (folder/'gfxinfo.txt').write_text(sh('dumpsys','gfxinfo',P))
 (folder/'memory.txt').write_text(sh('dumpsys','meminfo',P))
 page.close()
 sh('am','force-stop',P)
 launcher()
 see('18-return','home_change_city')
 enter()
 check('restore_storage',1000,value())
 check('restore_display',1000,counter())
 check('restore_sound','false',prefs().get('tasbih_bead_sound','true'))
 check('restore_unlimited','0',prefs().get('tasbih_target'))
 check('restore_phrase','1',prefs().get('tasbih_phrase'))
 snap('19-restored',ui())
 event('summary',failed=failures,stored=prefs())

from pathlib import Path
from contextlib import contextmanager
import numpy as np
from scipy.signal import correlate,find_peaks
import tempfile
MEDIA=folder
SAMPLE=Path("app/src/main/res/raw/tasbih_bead.wav")
def run(*a,**kw):return subprocess.run([str(x) for x in a],check=True,timeout=60,**kw)
def decode_audio(path):
    result = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-map', '0:a:0',
                             '-af', 'aresample=12000:async=1:first_pts=0', '-ac', '1', '-ar', '12000', '-f', 'f32le', '-'], capture_output=True)
    return np.frombuffer(result.stdout, dtype='<f4') if result.returncode == 0 else np.array([])


def impact_times(path):
    waveform = decode_audio(path)
    sample = decode_audio(SAMPLE)
    if len(waveform) < len(sample) or np.max(np.abs(waveform)) < .0001:
        return []
    match = np.abs(correlate(waveform, sample, mode='valid', method='fft'))
    times, _ = find_peaks(match, distance=round(.1 * 12000), height=np.max(match) * .30)
    return [round(float(t) / 12000, 3) for t in times]


def numeral_changes(path):
    # Sample only the white numeral inside the dial, excluding the changing orange arc.
    data = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(path), '-an', '-vf',
        'fps=30:start_time=0,scale=360:640,crop=52:29:154:411,format=gray', '-f', 'rawvideo', '-'])
    masks = np.frombuffer(data, dtype=np.uint8).reshape(-1, 29, 52) > 204
    assert masks[0].sum() > 30, 'Missing initial numeral in the device capture'
    base = masks[0]
    times = []
    for i in range(1, len(masks)-1):
        if np.sum(base != masks[i]) >= 15 and np.sum(base != masks[i+1]) >= 15:
            times.append(round(i/30, 3))
            base = masks[i+1]
    return times


def longest_blank_interval(movie):
    # Use the actual muxed video timeline. The crop excludes native navigation
    # icons and bars so they cannot disguise a nearly uniform dark WebView.
    fps = 20
    pixels = subprocess.check_output(['ffmpeg','-v','error','-i',str(movie),'-an','-vf',
        f'fps={fps}:start_time=0,scale=80:144:flags=area,crop=72:112:4:16','-pix_fmt','rgb24','-f','rawvideo','-'])
    frames = np.frombuffer(pixels,dtype=np.uint8).reshape(-1,72*112,3)
    assert len(frames), 'The entrance recording has no decodable frames'
    flat = []
    for frame in frames:
        median = np.median(frame, axis=0)
        contrast = np.max(np.abs(frame-median),axis=1)
        flat.append(median.max() < 75 and np.mean(contrast > 10) < .02)
    # Difference across two padded endpoints covers runs at either end of the clip.
    changes = np.flatnonzero(np.diff(np.r_[False,flat,False])).reshape(-1,2)
    start,end = max(changes,key=lambda pair: pair[1]-pair[0],default=(0,0))
    return {'duration_seconds': round((int(end)-int(start))/fps,2),
            'start_seconds': int(start)/fps if end else None, 'end_seconds': int(end)/fps if end else None,
            'analysis_fps': fps}


@contextmanager
def device_recording(temp, name):
    # Both encoders run in the guest. scrcpy preserves their device presentation
    # timestamps when muxing. Host audio and wall-clock video are never combined.
    movie = MEDIA / (name + '.mp4')
    raw = temp / (name + '-guest.mp4')
    log = MEDIA / (name + '-recorder.txt')
    with log.open('w') as journal:
        recorder = subprocess.Popen(['stdbuf', '-oL', '-eL', os.environ['SCRCPY_BIN'], '--no-playback', '--no-window', '--no-control',
            '--require-audio', '--audio-codec=aac', '--audio-source=output', '--video-codec=h264',
            '--max-size=960', '--max-fps=30', '--video-bit-rate=4M', '--audio-bit-rate=192K',
            '--record=' + str(raw)], stdout=journal, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic()+35
            while not (raw.exists() and raw.stat().st_size > 0) and 'Recording started to' not in log.read_text(errors='replace'):
                if recorder.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError('Android recorder did not start: ' + log.read_text()[-1600:])
                time.sleep(.1)
            yield
        finally:
            if recorder.poll() is None:
                recorder.send_signal(signal.SIGINT)
            recorder.wait(timeout=15)
            if sys.exc_info()[0] is not None and raw.is_file():
                shutil.copyfile(raw, movie)
    assert recorder.returncode == 0, log.read_text()[-1600:]
    run('ffmpeg','-loglevel','error','-y','-i',raw,'-map','0:v:0','-map','0:a:0','-c','copy',
        '-movflags','+faststart',movie)



def avsync():
 reset()
 assert value()==0
 # The audio feed is captured only from the Android guest through scrcpy.
 # The emulator runs headless with -noaudio; nothing is played by the host.
 for enabled,name in [(False,'mute-audio'),(True,'count-audio')]:
  if enabled:
   tap('tasbih_settings');tap('tasbih_sound',4);back();time.sleep(.8)
  check('sound_enabled_'+name,str(enabled).lower(),prefs().get('tasbih_bead_sound'))
  with tempfile.TemporaryDirectory() as d:
   with device_recording(Path(d),name):
    time.sleep(1.3)
    for i in range(4):
     sh('input','tap',340,722);time.sleep(.85)
    time.sleep(1.25)
   movie=MEDIA/(name+'.mp4')
   size=movie.stat().st_size
   changes=numeral_changes(movie)
   hits=impact_times(movie)
   wave=decode_audio(movie)
   event('media',name=name,bytes=size,numbers=changes,hits=hits,samples=len(wave),peak=float(np.max(np.abs(wave))) if len(wave) else 0)
   check(name+'_digits',4,len(changes))
   check(name+'_track',True,len(wave)>12000)
   check(name+'_sound',4 if enabled else 0,len(hits))
   if enabled and len(hits)==len(changes)==4:
    check(name+'_sync',True,all(-.15<q-p<.35 for p,q in zip(changes,hits)))


def preview_cancel():
 expected=(value(),prefs().get('tasbih_phrase','0'),prefs().get('tasbih_target','33'))
 choose('count')
 tap('tasbih_phrase_2',3)
 tap('tasbih_target_99',3)
 snap('12-pending',ui())
 back()
 time.sleep(.8)
 after=(value(),prefs().get('tasbih_phrase','0'),prefs().get('tasbih_target','33'))
 check('changing_mind_keeps_progress',expected,after)
 check('closed_without_reset',expected[0],counter())

def layouts():
 global page,W,H
 def view(lang,name,n):
  xml=Path('app/src/main/res')/('values' if lang=='en' else 'values-'+lang)/'strings.xml'
  data={e.get('name'):e.text.replace("\\'","'") for e in ET.parse(xml).getroot().findall("string") if e.get('name','').startswith('zikr_')}
  info=read_js(page,"""(()=>{
   function box(id){
    const e=document.getElementById(id),r=e.getBoundingClientRect();
    let x=r.left+r.width/2,y=r.top+r.height/2;
    return {text:e.textContent.trim(),x:r.x,y:r.y,w:r.width,h:r.height,end:r.bottom,right:r.right,hit:document.elementFromPoint(x,y)?.id};
   }
   return {word:box('arabic'),name:box('transcription'),meaning:box('translation'),dial:box('count'),
    goal:box('goal'),dialBounds:box('dial'),width:document.body.clientWidth,height:document.body.clientHeight,
    lang:document.documentElement.lang};
  })()""")
  entry=dict(requested=lang,phrase=n+1,kind=name,actual=info)
  layouts_data.append(entry)
  (folder/'geometry.json').write_text(json.dumps(layouts_data,indent=2,ensure_ascii=False))
  ah=info['height'];aw=info['width']
  check(name+'_locale',lang,info['lang'].split('-')[0])
  for k,key in [('name','name'),('meaning','meaning')]:
   check(name+'_'+k,data['zikr_'+str(n+1)+'_'+key],info[k]['text'])
  for k in ['word','name','meaning','dial','goal']:
   hit='dial-control' if k in ['dial','goal'] else 'phrase-control'
   check(name+'_hit_'+k,hit,info[k]['hit'])
   check(name+'_bounds_'+k,True,info[k]['x']>=-1 and info[k]['right']<=aw+1 and info[k]['y']>0 and info[k]['end']<ah)
  check(name+'_caption_above_beads',True,info['meaning']['end']<=ah*.48)
  check(name+'_digits',True,info['dial']['w']<info['dialBounds']['w']*.93)
  snap(name)
 layouts_data=[]
 for n in range(6):
  choose('count')
  tap('tasbih_phrase_'+str(n),4)
  tap('tasbih_quick_done',4)
  time.sleep(1)
  view('ru','20-ru-'+str(n+1),n)
 for code in ('en','az','tr','uz','kk','tg','ky','ru'):
  page.close()
  sh('am','start','-S','-W','-n',P+'/.MainActivity','--es','qa_screen','tasbih','--es','qa_lang',code,'--ez','qa_onboarded','true')
  time.sleep(1)
  page=connect_scene()
  for _ in range(60):
   if read_js(page,"document.body.dataset.entry")=='ready':break
   time.sleep(.2)
  time.sleep(.65)
  view(code,'21-'+code+'-6',5)

init=time.monotonic()
failures=[]
try:
 sh('settings','put','secure','immersive_mode_confirmations','confirmed')
 capture=subprocess.Popen(["adb","logcat","-v","threadtime","*:W"],stdout=(folder/"recent-warnings.txt").open("w"))
 W,H=720,1280
 sh('wm','size','720x1280')
 sh('wm','density',320)
 sh('cmd','uimode','night','no')
 sh('svc','wifi','disable');sh('svc','data','disable')
 sh('settings','put','system','accelerometer_rotation',0)
 sh('settings','put','system','user_rotation',0)
 sh('settings','put','secure','location_mode',0)
 sh('settings','put','global','animator_duration_scale','0')
 sh('cmd','locale','set-app-locales',P,'--user','0','--locales','ru')
 unlock()
 time.sleep(2)
 event('device',version=sh('getprop','ro.build.version.sdk'),size=sh('wm','size'),density=sh('wm','density'),font=sh('settings','get','system','font_scale'),dark='no',animation=sh('settings','get','global','animator_duration_scale'))
 def direct():
  sh('am','start','-S','-W','-n',P+'/.MainActivity','--es','qa_screen','tasbih','--es','qa_lang','ru','--ez','qa_onboarded','true')
 def ready():
  global page,W,H
  time.sleep(2)
  page=connect_scene()
  for _ in range(60):
   if read_js(page,"document.body.dataset.entry")=='ready':break
   time.sleep(.2)
  time.sleep(.7)
  W,H=read_js(page,"[Math.round(document.body.clientWidth*devicePixelRatio),Math.round(document.body.clientHeight*devicePixelRatio)]")
  event('ready',screen=[W,H],scene=read_js(page,"[innerWidth,innerHeight,document.body.dataset.entry]"))
 def record_view(test):
  info=read_js(page,"""(()=>{
   function box(id){
    const e=document.getElementById(id),r=e.getBoundingClientRect();
    let x=r.left+r.width/2,y=r.top+r.height/2;
    return {text:e.textContent.trim(),x:r.x,y:r.y,w:r.width,h:r.height,end:r.bottom,right:r.right,hit:document.elementFromPoint(x,y)?.id};
   }
   return {word:box('arabic'),name:box('transcription'),meaning:box('translation'),dial:box('count'),
    goal:box('goal'),dialBounds:box('dial'),width:document.body.clientWidth,height:document.body.clientHeight,
    lang:document.documentElement.lang};
  })()""")
  event('geometry',variant=test,data=info)
  tree=ui()
  for retry in range(3):
   if any(n.get('class')=='android.widget.Button' and n.get('clickable')=='true' for n in tree.iter('node')):break
   event('webview_accessibility_wait',screen=test,attempt=retry+1)
   tree=ui()
  snap(test,tree)
  dial=info['dialBounds']
  margin=dial['w']*.12
  for k in ('dial','goal'):
   check(test+'_ring_'+k,True,info[k]['x']>=dial['x']+margin and info[k]['right']<=dial['right']-margin and info[k]['y']>=dial['y']+margin and info[k]['end']<=dial['end']-margin)
  for k in ['word','name','meaning','dial','goal']:
   hit='dial-control' if k in ['dial','goal'] else 'phrase-control'
   check(test+'_hit_'+k,hit,info[k]['hit'])
   check(test+'_bounds_'+k,True,info[k]['x']>=-1 and info[k]['right']<=info['width']+1 and info[k]['y']>0 and info[k]['end']<info['height'])
  check(test+'_display',value(),counter())
  check(test+'_buttons',3,len([n for n in tree.iter('node') if n.get('class')=='android.widget.Button' and n.get('clickable')=='true' and n.get('focusable')=='true']))
 direct()
 ready()
 tap('tasbih_settings')
 tap('tasbih_sound',4)
 back()
 time.sleep(.8)
 record_view("11-port")
 try:
  send(mode='accessCount')
  time.sleep(1)
  check('access_count',1,value())
  check('access_count_visible',1,counter())
  send(mode='accessDial')
  see('12-access-dial','tasbih_quick_done')
  back()
  time.sleep(.7)
  send(mode='accessPhrase')
  see('13-access-phrase','tasbih_quick_done')
  back()
  time.sleep(.7)
  check('no_extra_count_access',1,value())
 except Exception as ae:
  event('access_failure',error=str(ae)[:600])
  failures.append('access')
  page.close()
  direct()
  ready()
 choose('translation')
 see('14-meaning','tasbih_quick_done')
 tap('tasbih_phrase_5',4)
 tap('tasbih_quick_done',4)
 time.sleep(.9)
 check('new_phrase',5,int(prefs().get('tasbih_phrase',0)))
 sh('input','tap',340,706)
 time.sleep(1)
 check('initial_count',1,value())
 page.close()
 sh('settings','put','system','font_scale','1.65')
 sh('wm','size','640x1120')
 time.sleep(1)
 direct()
 ready()
 record_view("15-narrow-font")
 choose('count')
 snap('16-picker-large',ui())
 back()
 time.sleep(.8)
 check('large_back',1,value())
 page.close()
 sh('settings','put','system','user_rotation','1')
 time.sleep(2.4)
 tree=ui()
 snap('17-rotation',tree)
 if not any(n.get('resource-id')=='tasbih_settings' for n in tree.iter('node')):
  event('returned_to_non_scene_after_rotation')
  direct()
 ready()
 if W<=H:
  event("forced_landscape_after_locked_orientation")
  page.close()
  sh('settings','put','system','user_rotation',0)
  sh('wm','size','1120x640')
  time.sleep(2)
  direct()
  ready()
 check("landscape_dimensions",True,W>H)
 record_view("18-landscape")
 check('rotate_keeps_count',1,value())
 check('rotate_keeps_display',1,counter())
 choose('transcription')
 see('19-landscape-sheet','tasbih_phrase_0')
 back()
 time.sleep(.8)
 check('landscape_back',1,value())
 choose('count')
 tap('tasbih_target_100',7)
 tap('tasbih_quick_done',7)
 time.sleep(1)
 check('goal_setting_100','100',prefs().get('tasbih_target'))
 tree=ui()
 if node(tree,'tasbih_settings') is None or not value()==1:raise RuntimeError('Scene missing before rotated taps')
 for i in range(99):
  if i%10==0:
   focus=next((x for x in sh('dumpsys','window').splitlines() if 'mCurrentFocus=Window{' in x),'')
   if P+'/' not in focus:raise AssertionError(('Window changed before contacts',focus))
   event('progress',n=i+1,visible=counter(),saved=value())
  sh('input','tap',int(W*.4),int(H*.55))
  time.sleep(.025)
 time.sleep(1)
 check('goal_100_rotated',100,counter())
 record_view("20-landscape-100")
 if failures:raise AssertionError(str(failures))
except Exception as e:
 traceback.print_exc()
 event('failure',why=str(e)[:1200])
 try:
  tree=ui()
  snap('failure',tree)
  print('LAST_UI',[(n.get('text','')[:45],n.get('resource-id'),n.get('bounds')) for n in tree.iter('node') if n.get('text') or n.get('resource-id')][-28:])
 except Exception:snap('failure')
 sys.exit(1)
finally:
 capture.terminate()
 (folder/'frames.txt').write_text(sh('dumpsys','gfxinfo',P))
 (folder/'crashes.txt').write_text(sh('logcat','-b','crash','-d'))
 (folder/'logs.txt').write_text(sh('logcat','-d','-t','1500'))
