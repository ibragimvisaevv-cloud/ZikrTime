"""Paired tests on disposable AVDs with real app APKs and synthetic private profiles."""
from pathlib import Path
import statistics,hashlib
c=Path("tools/ci/guide_journeys.py")
exec(compile(c.read_text().split("\ndef fresh_skip_and_upgrade():")[0],str(c),"exec"))
def metric(label,**kw):
    d=dict(test=label,version=ver,**kw)
    print("ZTMETRIC",json.dumps(d,ensure_ascii=False),flush=True)
    with (OUT/"metrics.jsonl").open("a") as out:out.write(json.dumps(d,ensure_ascii=False)+"\n")

def pref():
    seed("light",True,True)
    p=prefs_tree()
    for node in p.iter():
        key=node.get('name')
        if key=="city":node.text="Грозный"
        if key=="city_id":node.text="grozny"
        if key=="lat":node.set("value","43.3178")
        if key=="lon":node.set("value","45.6949")
    write_tree(p)
import traceback
def start(route):
    shell("am", "start", "-S", "-W", "-n", PKG + "/.MainActivity", "--es", "qa_screen", route,
          "--es", "qa_lang", "ru", "--ez", "qa_onboarded", "true")
    time.sleep(1)

def save(name):
    root = ui()
    (OUT / ("regional-" + name + ".xml")).write_text(ET.tostring(root, encoding="unicode"))
    screenshot("regional-" + name)
    return root

def tap_node(node):
    left, top, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
    shell("input", "tap", (left + right) // 2, (top + bottom) // 2)


def journal():
    def verify_mark(mark, word):
        row = locate_control("journal_FAJR")
        texts = " ".join(" ".join([n.get("text", ""), n.get("content-desc", "")]) for n in row.iter()).lower()
        assert (word in texts or find_control(ui(), "journal_state_FAJR_" + mark) is not None), (mark, texts)
    def counts():
        return {k: int(locate_control("journal_count_" + k).get("text")) for k in ["DONE", "MADE_UP", "MISSED"]}
    start("home")
    tap_control("home_prayer_journal")
    before = counts()
    tap_control("journal_previous")
    tap_control("journal_FAJR")
    tap_control("journal_MISSED")
    verify_mark("MISSED", "пропущ")
    save("journal-missed")
    start("home")
    tap_control("home_prayer_journal")
    missed = counts()
    assert missed == {**before, "MISSED": before["MISSED"] + 1}, (before, missed)
    tap_control("journal_previous")
    verify_mark("MISSED", "пропущ")
    tap_control("journal_FAJR")
    tap_control("journal_MADE_UP")
    verify_mark("MADE_UP", "восполн")
    save("journal-made-up")
    start("home")
    tap_control("home_prayer_journal")
    made_up = counts()
    assert made_up == {**before, "MADE_UP": before["MADE_UP"] + 1}, (before, made_up)
    return {"previous_day": True, "missed_mark_survived_restart": True, "made_up": True}

def reading():
    start("home")
    tap_control("home_reading_reminders")
    locate_control("reading_BEDTIME")
    locate_control("reading_FRIDAY")
    save("reading")
    tap_control("reading_open_BEDTIME")
    locate_control("reading_target_2_255")
    save("reading-bedtime")
    start("home")
    tap_control("home_reading_reminders")
    tap_control("reading_open_FRIDAY")
    locate_control("reading_target_18_1")
    save("reading-friday")
    return {"bedtime": "2:255", "friday": "18:1"}

def sound():
    put_pref("alarm_on", "boolean", "true")
    put_pref("alarm_sound", "string", "system")
    put_pref("notify", "boolean", "true")
    put_pref("notify_adhan", "boolean", "false")
    start("prayer_settings")
    locate_control("prayer_brief_tone")
    save("brief-notifications")
    start("alarm")
    locate_control("alarm_last_signal")
    locate_control("alarm_tone_choose")
    save("alarm")
    tap_control("alarm_tone_choose")
    picker = ui()
    assert any(n.get("package", "") not in ("", PKG, "com.android.systemui") for n in picker.iter("node"))
    shell("input", "keyevent", "4")
    return {"android_ringtone_picker_opened": True}



ver=58
adb("install","images/58.apk")
shell("cmd","locale","set-app-locales",PKG,"--user",0,"--locales","ru")
shell('pm','grant',PKG,'android.permission.POST_NOTIFICATIONS')
shell('settings','put','system','time_12_24','24')
shell("wm","size","1080x2530")
shell("wm","density",375)
pref()
def inventory():
 p=prefs()
 return {k:v for k,v in p.items() if k.startswith(('prayed_', 'journal_', 'prayer_journal_', 'reading_enabled_', 'reading_time_', 'prayer_days', 'personal_progress_', 'city_id', 'limit'))}
def back():
 shell("input","keyevent",4);time.sleep(.65)
def marks():
 start('prayer_journal')
 tap_control('journal_previous')
 def select(k):
  tap_control('journal_FAJR');tap_control('journal_'+k)
 def exists(k):
  root=ui()
  items=[(x.get("text"),x.get("content-desc"))for x in root.iter('node') if 'FAJR' in x.get('resource-id','')]
  assert find_control(root,'journal_state_FAJR_'+k) is not None, (k,items)
 for k in ['UNMARKED','DONE','UNMARKED','MISSED','MADE_UP','DONE']:
  select(k)
  exists(k)
  metric('status',prayer='fajr',status=k,state=inventory())
 for item in ['DHUHR','ASR','MAGHRIB','ISHA']:
  tap_control('journal_'+item); tap_control('journal_DONE')
 full=save('full-day')
 assert find_control(full,'journal_SUNRISE')is None
 day=inventory()
 metric('full-day',state=day)
 assert len([v for k,v in day.items() if k.startswith('prayed_') and isinstance(v,list) and len(v)==5])==1
 tap_control('journal_FAJR');back()
 assert inventory()==day
 tap_control('journal_next')
 tap_control('journal_previous')
 tap_control('journal_FAJR');tap_control('journal_UNMARKED')
 state=inventory()
 assert all('FAJR' not in v for k,v in state.items() if k.startswith('prayed_') and isinstance(v,list))
 metric('remove',state=state)
 return {'all_statuses':True, 'five':True, 'cancel':True}
def reminders():
 start("reading_reminders")
 for which in ['BEDTIME','FRIDAY']:
  k="reading_enabled_"+which
  old=prefs().get(k,'false')
  tap_control('reading_'+which)
  assert prefs().get(k,'false')!=old,inventory()
  tap_control('reading_time_'+which)
  picker=save('time-'+which)
  assert any("time" in n.get("resource-id","").lower() and n.get("resource-id","").startswith("android:") for n in picker.iter('node'))
  back()
  value=inventory()
  start("reading_reminders")
  locate_control('reading_'+which)
  assert inventory()==value
  tap_control('reading_'+which)
  assert prefs().get(k,'false')==old
  metric('reading-time-dialog',kind=which,rollback=old)
 return {'bedtime':True,'friday':True}
def clear():
 start('progress')
 before=inventory()
 tap_control('personal_progress_clear');locate_control('personal_progress_clear_confirm')
 save('clear-preview');back()
 assert inventory()==before
 tap_control('personal_progress_clear');tap_control('personal_progress_clear_confirm')
 time.sleep(1)
 after=inventory()
 assert after.get('city_id')=='grozny' and after.get('limit')==before.get('limit')
 assert not [k for k in after if k.startswith(('journal_','prayer_journal_'))],after
 start("prayer_journal")
 for k in ['MISSED','MADE_UP','DONE']:
  assert int(locate_control('journal_count_'+k).get('text'))==0,(k,inventory())
 save('cleared')
 return {'only_disposable_seed':True,'before':before,'after':after}
failures=[]
for name,check in [('journal',journal),('marks',marks),('reading',reading),('reminders',reminders),('clear-personal',clear),('sound-picker',sound)]:
 try:
  result=check()
  metric(name,ok=True,result=result)
 except Exception as exc:
  traceback.print_exc()
  failures.append(name)
  try:
   state=ui()
   metric(name,ok=False,reason=str(exc)[:155],screen=[n.get('resource-id')or n.get('text') for n in state.iter('node') if n.get('resource-id') or n.get('text')][:25],profile=inventory())
   capture(name+'-fail',state)
  except Exception:traceback.print_exc()
metric('final',errors=failures)
assert not failures,failures
