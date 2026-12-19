import json
from pathlib import Path
for phase in ('before','after'):
 root=Path('reports/api31/enabled')/phase
 state=json.loads((root/'snapshot.json').read_text())
 print('SNAPSHOT',phase,state['boot'],state['number'],state['date'],state['uptime'])
 for a in state['active']:
  print('ALARM',a['block'])
 print('RAW', (root/'alarm.txt').read_text()[:3450])
 if (root/'broadcasts.txt').exists():
  print('BROADCAST',[s.strip()[:165]for s in (root/'broadcasts.txt').read_text().splitlines()if 'BOOT_COMPLETED' in s or 'com.zikrtime.app' in s][:30])