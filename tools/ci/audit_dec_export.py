"""Collect an allowlist of synthetic emulator evidence. No APK, raw logs or preferences leave Actions."""
import base64, hashlib, json, os, re, subprocess, tempfile, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
assert os.environ["GITHUB_REF"] == "refs/heads/ci/audit-dec-baseline"
repo=os.environ["GITHUB_REPOSITORY"]
def cmd(*args):
    return subprocess.check_output(args, timeout=100)
def gh(path):
    return json.loads(cmd("gh","api",f"repos/{repo}/actions/{path}"))
def digest(data):
    return hashlib.sha256(data).hexdigest()

spec=json.loads(Path("tools/ci/audit_dec_sources.json").read_text())
group=spec["label"]
assert re.fullmatch(r"[a-z0-9-]+",group)
dest=Path("evidence/dec-2026") / group
dest.mkdir(exist_ok=True,parents=True)
root=Path(tempfile.mkdtemp())
out=root/"bundle"
out.mkdir()
details=[]
for row in spec["runs"]:
    run=int(row["id"])
    info=gh(f"runs/{run}")
    assert info["head_branch"]=="ci/audit-dec-baseline" and info["head_sha"]==row["sha"]
    artifacts=gh(f"runs/{run}/artifacts")["artifacts"]
    for name in row["names"]:
        assert re.fullmatch("audit-(26|31|35|36|mixed|cycles)|isolated-junit", name)
        artifact=next((x for x in artifacts if x["name"]==name),None)
        if artifact is None:
            print("Pending",name,run)
            continue
        target=out/name
        target.mkdir()
        aid=artifact["id"]
        summary={"run":run,"sha":row["sha"],"name":name,"id":aid,"digest":artifact["digest"],"url":f"https://github.com/{repo}/actions/runs/{run}/artifacts/{aid}"}
        archive=root/(name+".zip")
        with archive.open('wb') as fh:
            subprocess.run(["gh","api",f"repos/{repo}/actions/artifacts/{aid}/zip"],stdout=fh,check=True,timeout=170)
        with archive.open('rb') as f:assert "sha256:"+hashlib.file_digest(f,"sha256").hexdigest()==summary["digest"]
        with zipfile.ZipFile(archive) as z:
            files=z.namelist()
            if name=="isolated-junit":
                totals=dict(tests=0,failures=0,errors=0,skipped=0)
                suites=[]
                for filename in files:
                    if not filename.endswith(".xml"):continue
                    suite=ET.fromstring(z.read(filename))
                    for key in totals:totals[key]+=int(suite.get(key,"0"))
                    suites.append({"class":suite.get("name"),"tests":[x.get("name") for x in suite.findall("testcase")]})
                summary.update(**totals,suites=len(suites))
                (target/"junit.json").write_text(json.dumps(suites,ensure_ascii=False,indent=2))
            else:
                if "crashes.txt" in files:
                    print("CRASH BUFFER",name,z.read("crashes.txt").decode("utf-8","replace")[:4500])
                for xml in sorted(f for f in files if re.search(r"^seed-0[012]-[^.]+\.xml$",f)):
                    snap=ET.fromstring(z.read(xml))
                    labels=[(n.get("package"),n.get("class"),n.get("text","")[:44]) for n in snap.iter("node")]
                    print("ROOT",name,xml,len(labels),labels[:5])
                if "logcat.txt.gz" in files:
                    import gzip
                    lines=gzip.decompress(z.read("logcat.txt.gz")).decode("utf-8","replace").splitlines()
                    selected=[s for s in lines if re.search("(am_crash|am_anr|ANR in |FATAL EXCEPTION|Fatal signal|WindowManager.*(display.*freeze|Unable to|Application Not Responding)|Force finishing activity)",s)]
                    print("SYSTEM",name,len(selected),[l[:230] for l in selected[:12]])
                    selected=[s for s in lines if "wm_set_resumed_activity" in s or "wm_focus_changed" in s]
                    print("WINDOWS",name,[l[:180] for l in selected[-6:]])
                summary["screens"]=len([f for f in files if f.startswith("screens/") and f.endswith(".png")])
                summary["videos"]=[s for s in files if re.fullmatch(r"[0-9a-z-]+\.mp4",s)]
                summary["app_crash_or_anr_events"]=len(z.read("event-failures.txt").splitlines()) if "event-failures.txt" in files else None
                summary["error_reports"]=[s for s in files if s.endswith("-error.txt")]
                for key in ("audit.jsonl","duration.jsonl","commands.sh","signed.sha256","debug.sha256","avd.txt"):
                    if key not in files:continue
                    raw=z.read(key)
                    if key.endswith(".jsonl"):
                        entries=[json.loads(line) for line in raw.splitlines() if line.strip()]
                        # No raw errors, URLs, crash traces or device identifiers.
                        for x in entries:
                            if "error" in x:x["error"]="see original Actions artifact"
                            if "result" in x and x["category"]=="download":
                                x["result"]={k:v for k,v in x["result"].items() if k in ["status","bytesDownloaded","totalBytes"]}
                        raw=("\n".join(json.dumps(x,ensure_ascii=False) for x in entries)+"\n").encode()
                        if key=="audit.jsonl":
                            bursts=[x for x in entries if x["kind"]=="random"]
                            summary.update(routes=[x["route"] for x in entries if x["kind"]=="screen"],random_blocks=len(bursts),injected=sum(x["injected"] for x in bursts),samples=sum(x["samples"] for x in bursts),foreground=sum(x["foreground"] for x in bursts),changed=sum(x["labels_changed"] for x in bursts),stable_frames=[x["route"] for x in bursts if x["distinct_samples"]<=1])
                        summary["last"]=entries[-1] if entries else None
                    if key=="commands.sh":assert all(s.startswith(b"adb shell monkey -p com.zikrtime.app ") for s in raw.splitlines())
                    (target/key).write_bytes(raw)
                names={
                    "audit-35":"home focus knowledge more shop city prayer_journal prayer_settings quran quran_audio tasbih 01-home-social-limits 02-focus-setup 03-daily-limit-block 04-first-blocking-question 05-earned-ten-minutes signed-upgraded signed-cold-0",
                    "audit-31":"home focus more knowledge shop city quran prayer_settings",
                    "audit-26":"home focus more knowledge shop city quran prayer_settings",
                    "audit-mixed":"CompactPrayerWidget-default launcher-0 reader-0 play-0 stored-114",
                    "audit-cycles":"tasbih-1000 tasbih-restored city-source-0 theme-0",
                }.get(name,"home focus").split()
                for file in names:
                    key="screens/"+file+".png"
                    if key not in files:continue
                    png=z.read(key)
                    if not png.startswith(b"\x89PNG\r\n\x1a\n"):continue
                    # Create thumbnails only. The original, unaltered recording and screens stay in the artifact.
                    subprocess.run(["convert","png:-","-thumbnail","428x856>","-strip","-quality","83",str(target/(file+".jpg"))],input=png,check=True,timeout=30)
        print(name,summary,flush=True)
        details.append(summary)
assert details, "No selected artifact has completed"
(dest/"manifest.json").write_text(json.dumps(details,indent=2,ensure_ascii=False))
(out/"manifest.json").write_bytes((dest/"manifest.json").read_bytes())
packed=root/"screens.zip"
with zipfile.ZipFile(packed,"w",compression=zipfile.ZIP_DEFLATED) as z:
    for f in sorted(out.rglob("*")):
        if f.is_file():z.write(f,f.relative_to(out))
raw=packed.read_bytes()
assert len(raw)<8000000
encoded=base64.b64encode(raw).decode("ascii")
pieces=[]
for i in range(0,len(encoded),252000):
    filename=f"part-{len(pieces):03d}.b64"
    pieces.append(filename)
    (dest/filename).write_text(encoded[i:i+252000]+"\n")
index={"bytes":len(raw),"sha256":digest(raw),"files":pieces}
(dest/"index.json").write_text(json.dumps(index,indent=2))
print(index)
