"""Wall-clock checks outside Compose Test's virtual scheduler on one isolated debug emulator."""
import subprocess as sp,re,time,xml.etree.ElementTree as ET
from pathlib import Path
out=Path('reader-out/wall')
out.mkdir(exist_ok=True,parents=True)
pkg='com.zikrtime.app'
def adb(*args, binary=False):
    data=sp.check_output(['adb',*map(str,args)],timeout=30)
    return data if binary else data.decode('utf-8','replace').strip()
def sh(*args):return adb('shell',*args)
def snap(name):
    (out/(name+'.png')).write_bytes(adb('exec-out','screencap','-p',binary=True))
def log(*fields):
    line='\t'.join(map(str,fields))
    print("WALLCLOCK",line,flush=True)
    with (out/'results.tsv').open('a') as f:f.write(line+'\n')
def xml(name):
    data=adb('exec-out','uiautomator','dump','/dev/tty')
    if '<?xml' not in data: raise ValueError('No Android hierarchy')
    data=data[data.index('<?xml'):data.index('</hierarchy>')+12]
    (out/(name+'.xml')).write_text(data)
    return ET.fromstring(data)
def control(tag, attempts=8):
    for i in range(attempts):
        try:
            root=xml(tag)
            node=next((x for x in root.iter('node') if x.get('resource-id','').split('/')[-1] in (tag,'quran_'+tag)),None)
            if node is None and tag=='timer_continue':
                node=next((x for x in root.iter('node') if x.get('text') in ('Продолжить чтение','Continue reading')),None)
            if node is not None:return node
        except ValueError:pass
        time.sleep(.25)
    raise RuntimeError('No control '+tag)
def tap(tag):
    n=control(tag)
    x1,y1,x2,y2=map(int,re.findall(r'\d+',n.get("bounds","")))
    assert x2>x1 and y2>y1,tag
    sh('input','tap',(x1+x2)//2,(y1+y2)//2)
    time.sleep(.42)
def prefs():
    data=sh('run-as',pkg,'cat','shared_prefs/quran_reading.xml')
    return {entry.get('name'):entry.get('value') or entry.text for entry in ET.fromstring(data)}
def launch():
    sh('am','start','-W','-n',pkg+'/.MainActivity','--es','qa_screen','quran','--ez','qa_onboarded','true','--es','qa_lang','ru')
    time.sleep(2)
    tap('read_entry')
    control('tools')
def wait_hidden_keyboard():
    if 'mInputShown=true' in sh('dumpsys','input_method'):
        sh('input','keyevent','BACK')
        time.sleep(.4)
try:
    # package reset only on the newly created, disconnected test emulator
    assert sh('getprop','ro.kernel.qemu') == '1' or sh('getprop','ro.boot.qemu') == '1'
    sh('pm','clear',pkg)
    launch()
    tap('quick_bookmark')
    assert prefs()['stop']=='1:1'
    log('bookmark','1:1')
    tap('tools')
    tap('timer_open')
    tap('timer_minutes')
    sh('input','keyevent','KEYCODE_MOVE_END','KEYCODE_DEL','KEYCODE_DEL','KEYCODE_DEL')
    sh('input','text','1')
    wait_hidden_keyboard()
    snap('minutes')
    tap('timer_start')
    control('timer_status')
    time.sleep(4.5)
    tap('timer_status')
    tap('timer_pause')
    p=prefs()
    ms=int(p['timer_remaining'])
    log('pause',ms,p['timer_paused'])
    assert p['timer_paused']=='true' and 0<ms<60000
    snap('paused')
    time.sleep(3)
    assert prefs()['timer_remaining']==str(ms)
    sh('am','force-stop',pkg)
    time.sleep(1.6)
    launch()
    p=prefs()
    log('cold',p['timer_remaining'],p['stop'],p['last'])
    assert p['timer_remaining']==str(ms) and p['stop']==p['last']=='1:1'
    tap('timer_status')
    tap('timer_pause')
    control('timer_status')
    time.sleep(5.5)
    log('resumed',prefs()['timer_remaining'])
    assert int(prefs()['timer_remaining']) < ms
    sh('input','keyevent','HOME')
    time.sleep(1.5)
    background=prefs()['timer_remaining']
    time.sleep(4)
    assert prefs()['timer_remaining']==background
    log('background',background)
    sh('am','force-stop',pkg)
    launch()
    time.sleep(int(background)/1000+3)
    control('timer_continue')
    snap('finished')
    p=prefs()
    assert p['timer_finished']=='true' and p['timer_remaining']=='0'
    log('finished',p['timer_remaining'])
    tap('timer_continue')
    tap('tools')
    tap('timer_open')
    tap('timer_start')
    tap('timer_status')
    tap('timer_cancel')
    assert prefs().get('timer_remaining')=='0' and prefs().get('timer_finished')=='false'
    log('cancel','OK')
    sh('am','force-stop',pkg)
    launch()
    tap('tools')
    tap('statistics_open')
    control('stats_today_time')
    snap('stats')
    log('complete','OK')
except Exception as exc:
    log('failure',type(exc).__name__,str(exc)[:150])
    snap('failure')
    raise
