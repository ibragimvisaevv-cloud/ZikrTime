from pathlib import Path
import csv, json, os, html, collections, shutil, subprocess as sp, hashlib, difflib
P=Path('audit-dec/patches/accessibility')
D=Path('audit-dec/results/accessibility')
D.mkdir(parents=True,exist_ok=True)
P.mkdir(parents=True,exist_ok=True)
root=Path('app/src/main/java/com/zikrtime/app/ui')
settings=root/'SettingsScreens.kt'
orig=(Path('reference')/settings).read_text()
new=settings.read_text()
marker='fun RadioLine('
def before(t):
 return [k for k in t[:t.index(marker)].splitlines() if not k.startswith('import ')]
def after(t):
 return t[t.index('fun PrayerSettingsScreen('):]
assert before(orig)==before(new) and after(orig)==after(new)
assert 'placeName(context, loc)' in new
base=new
delta=''.join(difflib.unified_diff(orig.splitlines(True),base.splitlines(True),fromfile='a/'+str(settings),tofile='b/'+str(settings)))
assert 'city_search' in delta
(D/'CityPicker.diff').write_text(delta)
(D/'SettingsScreens.kt.sample').write_text(base)
for p in [root/'Components.kt',root/'OnboardingScreen.kt',*sorted(Path('app/src/main/res').glob('values*/quran_features.xml')),*sorted(Path('app/src/main/res').glob('values*/a11y_choices.xml'))]:
 (P/p).parent.mkdir(parents=True,exist_ok=True)
 shutil.copy(p,P/p)
assert len(list(P.rglob('*.xml')))==16
for z in ('profiles','static','gallery'):
 assert Path('tools/access-summary/'+z+'.py').exists()
for meta in ('after-regular','after-compact','keyboard-after','reader-after','rotation-after','before-regular','before-compact','reader-before'):
 folder=D/meta
 assert 'none' in (folder/'network.txt').read_text().lower()
 # Exclude launcher previews and system windows. Leave only images from the application.
 for i in folder.rglob("00-drawer.*"):
  i.unlink()
 for i in folder.glob("*/00-*"):
  if i.is_file():i.unlink()
 for i in folder.glob("*/failure.*"):
  if i.is_file():i.unlink()
 if (folder/'crash.txt').exists():assert 'Process: com.zikrtime.app,' not in (folder/'crash.txt').read_text()
 for i in ('probe.log','service.txt'):
  if (folder/i).exists():(folder/i).unlink()
 for i in folder.glob("*/05-after-search.json"):
  assert 'com.android.permissioncontroller' not in i.read_text()

for z in ('profiles','static','gallery'):
 shutil.copy('tools/access-summary/'+z+'.py',D/(z+'.py'))
shutil.copy('tools/access-summary/README.md',D/'README.md')
for src in sorted(D.glob('*-*/run.log')):
 rows=[]
 for l in src.read_text().splitlines():
  if l.startswith('ZT_READER ') or l.startswith('ZTCUT '):
   rows.append(json.loads(l.split(' ',1)[1]))
 if rows:
  (src.parent/'events.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
for role in ('reader-before','reader-after'):
 log=(D/role/'run.log').read_text()
 assert 'touchExplorationEnabled=true' in log and 'Service[label=TalkBack' in log
for z in ('static','profiles','gallery'):
 sp.run(['python3',D/(z+'.py')],check=True)
with (D/'SHA256SUMS').open('w')as fo:
 for p in sorted(Path('audit-dec').rglob('*')):
  if p.is_file() and p!=D/'SHA256SUMS':
   fo.write(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.as_posix()+'\n')
print(f'{sum(p.is_file()for p in D.rglob("*"))} evidence files')