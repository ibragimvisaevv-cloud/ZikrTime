from pathlib import Path
import re, json, gzip
for api in (33,34,35):
    root=Path(f"inputs/final/{api}")
    out=Path(f"supplement/final/{api}")
    out.mkdir(exist_ok=True,parents=True)
    for key in ("before","after"):
        s=(root/f"permissions-{key}.txt").read_text()
        lines=[l.strip() for l in s.splitlines() if "POST_NOTIFICATIONS" in l or "permission." in l and ": granted=true" in l]
        print('PERMISSION',api,key,[l for l in lines if "POST_NOTIFICATIONS" in l])
        (out/f"android-permissions-{key}.txt").write_text('\n'.join(lines)+'\n')
    sequence=[]
    keyevents=[]
    with gzip.open(root/'logcat.txt.gz','rt',encoding='utf-8',errors='replace') as f:
        for i,line in enumerate(f,1):
            if re.search('POST_NOTIFICATIONS|GrantPermissionsActivity|permission_grant|permission_change|request_permissions|permissions_granted|PermissionControllerGrant|PermissionDecision|PermissionGroup|PermissionGrant|AutoGrantPermission|PermissionManagerService|NotificationPermission|android.intent.action.REQUEST_PERMISSIONS|permission_controller',line,re.I):
                if re.search(r'GrantPermissionsActivity|com.zikrtime.app|POST_NOTIFICATIONS',line):
                    sequence.append(f"{i}\t"+line.strip())
                    if 'POST_NOTIFICATIONS' in line or "Permission grant result" in line or 'PermissionControllerGrant' in line or 'PermissionDecision' in line or 'permission_grant' in line or 'permission_change' in line:
                        keyevents.append((i,line[:380].strip()))
    print("SIZE",api,len(sequence),len(keyevents))
    for k,x in keyevents[:36]:print("DECISION",api,k,x)
    (out/"permission-events.log").write_text('\n'.join(sequence)+'\n')
