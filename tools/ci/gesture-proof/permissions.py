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
    for k,x in keyevents:
        if 'com.zikrtime.app' in x:
            print("DECISION",api,k,x)
    with gzip.open(root/'logcat.txt.gz','rt',encoding='utf-8',errors='replace') as f:
        lines=f.readlines()
    for k,x in keyevents:
        if 'POST_NOTIFICATIONS' in x and 'com.zikrtime.app' in x:
            nearest=[(n+1,s.strip()) for n,s in enumerate(lines[max(0,k-300):k+30],max(0,k-300)) if re.search(r'GrantPermissionsActivity|permission_grant|permission_change|request_permissions|permissions_granted|PermissionControllerGrant|PermissionDecision|PermissionGroup|PermissionGrant|AutoGrantPermission|PermissionManagerService|NotificationPermission|android.intent.action.REQUEST_PERMISSIONS|permission_controller|grant result|com.zikrtime.widgetprobe|MotionEvent',s,re.I)]
            (out/f"detail-{k}.log").write_text("\n".join(f"{n} {s}" for n,s in nearest)+"\n")
            for n,s in nearest[-10:]:print("DETAIL",api,n,s[:260])
    (out/"permission-events.log").write_text('\n'.join(sequence)+'\n')

    import csv
    if api in (34,35):
        target=70091 if api==34 else 101595
        burst=47 if api==34 else 27
        if not (len(lines)>target and 'com.zikrtime.app' in lines[target-1] and 'POST_NOTIFICATIONS' in lines[target-1]):
            raise RuntimeError(f"Unknown chronology for API {api}")
        details=[]
        for i in range(target-420,target+35):
            line=lines[i-1]
            if re.search(r'(AppNotification|APP_NOTIFICATION_SETTINGS|NotificationSettings|com\.android\.settings|POST_NOTIFICATIONS|PermissionManager|permissioncontroller|ACTION_DOWN|ACTION_UP|InputDispatcher|foreground|onWindowFocusChanged|setNotificationsEnabled)',line,re.I):
                details.append(f"{i}\t"+line.strip())
        (out/"permission-transition.log").write_text("\n".join(details)+"\n")
        for l in details[-34:]:print("TRANS",api,l[:300])
        with (root/f"gestures-{burst:03d}.csv").open() as f:
            events=list(csv.DictReader(f))
        print("TAIL",api,events[-6:])
        (out/"sampled-input.json").write_text(json.dumps(events[-10:],indent=2))

    with gzip.open(root/'logcat.txt.gz','rt',encoding='utf-8',errors='replace') as f:
        interactions=[(i,x.strip()) for i,x in enumerate(f,1) if 'input_interaction: Interaction with:' in x]
    (out/"all-interactions.log").write_text("\n".join(f"{i}\t{l}" for i,l in interactions)+"\n")
    from collections import Counter
    windows=Counter()
    for i,l in interactions:
        m=re.search(r"Interaction with: [0-9a-f]+ ([a-z0-9_\.]+)/", l)
        windows[m[1] if m else "other"]+=1
    print("INTERACTIONS",api,dict(windows))
