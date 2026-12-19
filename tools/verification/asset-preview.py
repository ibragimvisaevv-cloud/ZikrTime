"""Capture real Android screens for the in-app illustrated guide.

No mock UI is painted. Screens are read-only examples on a disposable debug
profile. Every hotspot is taken from the accessibility bounds of the visible
control in the same screenshot. User data, permission grants, payments and
production writes are never used.
"""
import hashlib
import os
import traceback
from pathlib import Path

from PIL import Image

helpers = Path("tools/ci/guide_journeys.py")
exec(compile(helpers.read_text().split("\ndef fresh_skip_and_upgrade():")[0], str(helpers), "exec"))

ASSETS = OUT / "guide-assets" / "ru"
MANIFEST = {}
EVIDENCE = []
REUSED_CAPTURE_RUN = None


def route(screen):
    start(screen)
    root = ui()
    assert any(n.get("package") == PKG for n in root.iter("node")), screen
    return root


def local_setup():
    OUT.mkdir(exist_ok=True)
    (OUT / "screens").mkdir(exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    shell("wm", "density", "480")
    shell("wm", "size", "1080x2400")
    time.sleep(2)
    shell("settings", "put", "global", "sysui_demo_allowed", "1")
    shell("am", "broadcast", "-a", "com.android.systemui.demo", "-e", "command", "enter")
    shell("am", "broadcast", "-a", "com.android.systemui.demo", "-e", "command", "notifications", "-e", "visible", "false")
    shell("settings", "put", "system", "font_scale", "1.0")
    shell("am", "force-stop", PKG)
    shell("cmd", "locale", "set-app-locales", PKG, "--user", "0", "--locales", "ru")
    locale = shell("cmd", "locale", "get-app-locales", PKG, "--user", "0").strip()
    assert locale == f"Locales for {PKG} for user 0 are [ru]", locale
    seed("dark", onboarded=True, dismissed=True)


def specimen(topic, step, identifier, attribute="resource-id"):
    print("reading",topic,step,identifier,flush=True)
    locate_control(identifier, attribute)
    # A locator only establishes a usable visible part. A guide screenshot must
    # show the entire highlighted control, including a large tasbih counter.
    # Nudge inside its actual scrolling ancestor, then read fresh bounds again.
    for attempt in range(5):
        root = ui()
        node = find_control(root, identifier, attribute)
        raw, visible = bounds(node), visible_bounds(root, node)
        if raw == visible:
            break
        parents = {child: parent for parent in root.iter() for child in parent}
        owner = parents.get(node)
        while owner is not None and owner.get("scrollable") != "true":
            owner = parents.get(owner)
        if owner is None or attempt == 4:
            break
        left, top, right, bottom = visible_bounds(root, owner)
        if bottom - top < 150:
            break
        hidden_bottom = max(0, raw[3] - visible[3])
        hidden_top = max(0, visible[1] - raw[1])
        if not hidden_bottom and not hidden_top:
            break
        distance = min(max(72, hidden_bottom + hidden_top + 36), (bottom - top) // 3)
        middle = (top + bottom) // 2
        end = middle - distance if hidden_bottom else middle + distance
        # The inner leading gutter belongs to scrolling, outside the counter's
        # tap detector. Never drag the counter itself to make a screenshot fit.
        x = left + min(18, (right-left)//8)
        shell("input", "swipe", x, middle, x, end, 300)
        time.sleep(.25)
    assert raw == visible, (topic, step, identifier, "hotspot clipped", raw, visible)
    assert visible[2] > visible[0] and visible[3] > visible[1], identifier
    name = f"guide-source-{topic}-{step}"
    capture(name, root)
    png = OUT / "screens" / (name + ".png")
    with Image.open(png) as image:
        original = image.size
        left, top, right, bottom = visible
        assert 0 <= left < right <= original[0] and 0 <= top < bottom <= original[1]
        # Preserve the complete screenshot; normalized XML coordinates remain
        # valid after proportional reduction. 720px keeps zoomed labels legible.
        width = min(720, original[0])
        height = round(original[1] * width / original[0])
        filename = f"{topic}-{step}.webp"
        target = ASSETS / filename
        subprocess.run(["cwebp", "-quiet", "-q", "91", "-m", "6", "-resize", str(width), str(height), str(png), "-o", str(target)], check=True)
        with Image.open(target) as copy:
            assert copy.size == (width, height) and copy.format=="WEBP"
    spec = {"image": filename, "width": width, "height": height,
            "target": [round(left/original[0], 6), round(top/original[1], 6),
                       round(right/original[0], 6), round(bottom/original[1], 6)]}
    steps = MANIFEST.setdefault(topic, [None, None, None])
    assert 1 <= step <= 3 and steps[step-1] is None
    steps[step-1] = spec
    EVIDENCE.append({"topic": topic, "step": step, "control": identifier,
                     "attribute": attribute, "originalSize": original, "bounds": visible,
                     "pngSha256": hashlib.sha256(png.read_bytes()).hexdigest(),
                     "webpSha256": hashlib.sha256(target.read_bytes()).hexdigest()})
    persist()
    return root


def persist():
    (ASSETS / "manifest.json").write_text(json.dumps(MANIFEST, ensure_ascii=False, indent=2) + "\n")
    (OUT / "guide-capture-provenance.json").write_text(json.dumps({
        "sourceSha": os.environ.get("GUIDE_APK_SOURCE_SHA", ""),
        "sourceRun": os.environ.get("GUIDE_APK_SOURCE_RUN", ""),
        "debugApkSha256": hashlib.sha256(Path("apk/app-debug.apk").read_bytes()).hexdigest(),
        "profile": "disposable_debug_emulator", "locale": "ru", "theme": "dark",
        "imagesAreActualScreenshots": True, "productionWrites": False,
        "reusedCaptureRun": REUSED_CAPTURE_RUN,
        "captures": EVIDENCE,
    }, ensure_ascii=False, indent=2) + "\n")


def screenshot(name):
    target = OUT / "screens" / (name + ".png")
    with target.open("wb") as fd:
        subprocess.run(["adb","exec-out","screencap","-p"],stdout=fd,check=True,timeout=45)
    with Image.open(target) as im:
        im.load()
        assert max(hi-lo for lo,hi in im.getextrema()[:3]) > 50
    print(name,flush=True)

def note_error(name):
    print("CAPTURE FAILURE", name, traceback.format_exc(), flush=True)
    (OUT / ("error-"+name+".txt")).write_text(traceback.format_exc())
    try:
        root=capture("failure-"+name)
        print([(n.get("resource-id"), n.get("text","")[:55]) for n in root.iter("node") if n.get("resource-id") or n.get("text")][:75],flush=True)
    except Exception: traceback.print_exc()

def group(name,fn):
    try:
        fn()
    except Exception:
        note_error(name)

def home():
    route("home")
    for step, label in enumerate(("Намаз", "Лимиты", "Настройки"), 1):
        specimen("welcome", step, label, "text")
    specimen("prayer", 1, "home_change_city")
    specimen("tools", 3, "home_reading_reminders")
    specimen("prayer", 3, "prayer_notification_settings")
    specimen("journal", 2, "home_prayer_journal")
    node = find_control(ui(), "Фаджр: Отметить намаз", "content-desc")
    if node is None or bounds(node)[1] > 1700:
        shell("input", "swipe", 420, 1900, 420, 1040, 480)
        time.sleep(.5)
    specimen("journal", 1, "Фаджр: Отметить намаз", "content-desc")

def prayer():
    route("more")
    specimen("prayer", 2, "Время намаза", "text")
    route("prayer_journal")
    tap_control("journal_previous")
    tap_control("journal_FAJR")
    specimen("journal", 3, "journal_MADE_UP")

def limits():
    route("focus")
    specimen("limits", 1, "focus_choose_apps")
    specimen("limits", 2, "focus_settings_open")
    tap_control("focus_settings_open")
    specimen("limits", 3, "Ограничивать время", "text")

def access():
    route("focus")
    tap_control("focus_setup")
    specimen("permissions", 1, "Доступ к статистике использования", "text")
    specimen("permissions", 2, "Способ 1. Поверх других приложений", "text")
    specimen("permissions", 3, "focus_permissions_done")

def level():
    route("knowledge")
    specimen("knowledge", 1, "learning_level_1")
    tap_control("learning_level_1")
    tap_control("learning_level_confirm")
    specimen("knowledge", 2, "learning_start")
    specimen("knowledge", 3, "learning_review_start")

def qibla():
    route("qibla")
    specimen("tools", 1, "qibla_compass")

def tasbih():
    route("tasbih")
    specimen("tools", 2, "tasbih_counter")

def visual():
    for screen in ["about", "azkar", "shop","progress","zakat"]:
        capture("actual-"+screen, route(screen))

def tap_from(root, tag):
    node=find_control(root,tag)
    x,y,r,b=visible_bounds(root,node)
    assert r>x and b>y,(tag,(x,y,r,b))
    shell("input","tap",(x+r)//2,(y+b)//2)
    time.sleep(.55)

def settings_sample():
    shell("wm", "density", "420")
    time.sleep(.8)
    route("more")
    specimen("prayer",2,"Время намаза","text")
    shell("wm", "density", "480")
    capture("actual-settings",route("more"))
    shell("input","swipe",530,1910,530,605,500)
    time.sleep(.6)
    capture("actual-settings-lower")
    shell("input","swipe",530,1860,530,640,500)
    time.sleep(.6)
    capture("actual-settings-tools")
    capture("actual-journal",route("prayer_journal"))

def examples():
    # Keep the whole picture and all three selectors on screen at 360x960 dp.
    shell("wm", "size", "900x2400")
    shell("wm", "density", "400")
    time.sleep(1)
    route("guide")
    for j,k in enumerate(TOPICS):
        for i in [1,2,3]:
            if i>1: tap_from(root,"guide_step_"+str(i))
            root=observe("guide_hotspot",4)
            assert find_control(root,"guide_page_"+k) is not None, k
            step_node=find_control(root,"guide_step_"+str(i))
            assert step_node is not None
            hint=find_control(root,"guide_hotspot").get("content-desc","")
            print(k,i,step_node.get("selected"),step_node.get("checked"),hint,flush=True)
            assert step_node.get("selected")=="true" or step_node.get("checked")=="true" or str(i) in hint,(i,step_node.attrib,hint)
            assert find_control(root,"guide_screenshot") is not None
            capture(f"example-{k}-{i}",root)
            if (k,i) in [("prayer",1),("limits",3),("welcome",1)]:
                tap_from(root,"guide_zoom")
                z=observe("guide_zoom_dialog")
                capture(f"zoom-{k}-{i}",z)
                tap_from(z,"guide_zoom_close")
                root=observe("guide_step_1")
        if j<9: tap_from(root,"guide_next")


def script_guide_quran():
    route("quran")
    specimen("quran",1,"quran_read_entry")
    tap_control("quran_read_entry")
    root=observe("quran_mode_translation")
    if find_control(root,"quran_ayah_actions_1") is None:
        tap_control("quran_read_mode")
        root=observe("quran_ayah_actions_1")
    capture("actual-quran-before-save",root)
    tap_control("quran_ayah_actions_1")
    specimen("quran",3,"quran_action_bookmark")
    tap_control("quran_action_bookmark")
    capture("actual-quran-saved")
    tap_control("quran_bookmark_1")
    tap_control("quran_translation_1")
    root=capture("actual-reader-player")
    print("Options:",[(n.get("resource-id"), n.get("content-desc"), n.get("text")[:60]) for n in root.iter("node") if n.get("resource-id") or n.get("content-desc") or n.get("text")][:55])
    tag=next((n.get("resource-id") for n in root.iter("node") if re.search(r'(quran|audio|ayah).*(option|setting)',n.get("resource-id",""))),None)
    if not tag and find_control(root,"Настройки прослушивания","content-desc") is not None:
        tap_control("Настройки прослушивания","content-desc")
        tag="resolved"
    if tag:
        if tag!="resolved": tap_control(tag)
        root=capture("actual-reader-options")
        print("Repeats:",[(n.get("resource-id"), n.get("text")[:40]) for n in root.iter("node") if n.get("resource-id") or n.get("text")][:50])
        n=next((n for n in root.iter("node") if re.search(r'repeat.*3\Z',n.get("resource-id","")) or n.get("text") in ["3 раза","3 раз","3×"]),None)
        if n is not None:
            if n.get("resource-id"): specimen("quran",2,n.get("resource-id"))
            else: specimen("quran",2,n.get("text"),"text")
    if not MANIFEST["quran"][1]:
        raise AssertionError("Reader options not identified")

def script_places():
    places = json.loads(Path("shop-bot/places/berkat_yurt_verified_2026-11-07.json").read_text())["places"]
    first = places[0]
    put_pref("places_json", "string", json.dumps({"places": places, "seller_bot": "", "donate_url": ""}, ensure_ascii=False))
    put_pref("city", "string", "Беркат-Юрт")
    put_pref("city_id", "string", "")
    put_pref("lat", "float", str(first["lat"]))
    put_pref("lon", "float", str(first["lon"]))
    root=route("places")
    if find_control(root,"Скрыть карту","text") is not None:
        tap_control("Скрыть карту","text")
    specimen("places",1,"places_search")
    tap_control("place_card_"+first["id"])
    specimen("places",2,"place_details_expand")
    specimen("places",3,"place_details_route")


def inspect_home():
    shell("wm","density","420")
    time.sleep(.65)
    root=route("home")
    capture("actual-top",root)
    nav=[n for n in root.iter("node") if n.get("clickable")=="true" and bounds(n)[1] > 1980 and bounds(n)[3] > 2200 and bounds(n)[2]-bounds(n)[0] < 235]
    print("nav nodes",[(n.get("text"),n.get("content-desc"),n.get("resource-id"),n.get("bounds"),n.get("clickable")) for n in root.iter("node") if bounds(n)[1]>1900],flush=True)
    for k,i in [(1,0),(2,3),(3,4)]:
        if len(nav) not in [3,5]:
            for j,label in enumerate(["Намаз","Лимиты","Настройки"],1):
                attr="text" if find_control(root,label,"text") is not None else "content-desc"
                node=find_control(root,label,attr)
                assert node is not None
                navbounds=bounds(node)
                assert navbounds[1]>1980
                navrules=[q for q in root.iter("node") if q.get("clickable")=="true" and any(n is node for n in q.iter("node"))]
                if navrules: node=navrules[-1]
                if len(navrules)==0: raise ValueError(label)
                if j==1: newnav=[node,None,None,None,None]
                else: newnav[3 if j==2 else 4]=node
            nav=[q for q in newnav if q is not None]
        assert len(nav) in [3,5],len(nav)
        n=sorted(nav,key=lambda item:bounds(item)[0])[i if len(nav)==5 else k-1]
        l,t,r,b=bounds(n)
        assert 0<l<r<1080 and 1920<t<b<2400
        name=f"guide-source-welcome-{k}"
        png=OUT/"screens"/(name+".png")
        png.write_bytes((OUT/"screens"/"actual-top.png").read_bytes())
        (OUT/(name+".xml")).write_text(ET.tostring(root, encoding="unicode"))
        target=ASSETS/f"welcome-{k}.webp"
        subprocess.run(["cwebp","-quiet","-q","91","-m","6","-resize","720","1600",str(png),"-o",str(target)],check=True)
        MANIFEST.setdefault("welcome",[None,None,None])[k-1]={"image":target.name,"width":720,"height":1600,"target":[round(l/1080,6),round(t/2400,6),round(r/1080,6),round(b/2400,6)]}
        EVIDENCE.append({"topic":"welcome","step":k,"control":f"bottom-navigation-{i+1}","attribute":"clickable, sorted by x","originalSize":[1080,2400],"bounds":bounds(n),"pngSha256":hashlib.sha256(png.read_bytes()).hexdigest(),"webpSha256":hashlib.sha256(target.read_bytes()).hexdigest()})
        persist()
def home_controls():
    shell("wm","density","420")
    route("home")
    specimen("prayer",1,"home_change_city")
    specimen("tools",3,"home_reading_reminders")
def journal_home():
    route("home")
    shell("input","swipe",420,1860,420,1080,500)
    time.sleep(.8)
    specimen("prayer",3,"prayer_notification_settings")
    specimen("journal",2,"home_prayer_journal")
    specimen("journal",1,"Фаджр: Отметить намаз","content-desc")
def more_azkar():
    route("azkar")
    tap_control("azkar_evening_tab")
    capture("actual-evening")
    route("qibla")
    tap_control("qibla_view_open")
    capture("actual-kaaba")
def contacts():
    shop=json.loads(Path("app/src/main/assets/shop/catalog.json").read_text())
    shop["demo"]=True
    shop["sellers"]=[{"id":"only-demo","name":"Тестовый магазин","phone":"000","telegram":"example_demo","whatsapp":"000","instagram":"example_demo","address":"Тестовый адрес","city":"Город"}]
    shop["products"]=[{"id":"product-"+str(i),"seller":"only-demo","title":cat["names"]["ru"],"category":cat["id"]} for i,cat in enumerate(shop["categories"])]
    put_pref("shop_catalog","string",json.dumps(shop,ensure_ascii=False))
    put_pref("shop_catalog_at","string",str(int(time.time()*1000)))
    capture("actual-contacts",route("shop_seller"))
    for i in [1,2]:
        shell("input","swipe",505,1920,505,590,520)
        time.sleep(.8)
        capture("actual-products-"+str(i))

if __name__=="__main__":
    local_setup()
    task=sys.argv[1]
    if task=="recheck":
        shell("settings","put","secure","immersive_mode_confirmations","confirmed")
        for fn in (inspect_home,home_controls,journal_home,tasbih,more_azkar,contacts):
            group(fn.__name__,fn)
    elif task=="reader":
        group("quran",script_guide_quran)
        group("places",script_places)
    elif task=="refresh":
        for fn in (home,prayer,limits,access,level,qibla,tasbih,visual):
            group(fn.__name__,fn)
    elif task in ["before","after"]:
        group("examples",examples)
        group("settings",settings_sample)
    else: raise ValueError(task)
    print("Count",len(EVIDENCE),"XML files",len(list(OUT.glob("*.xml"))),flush=True)
    assert not list(OUT.glob("error-*.txt"))
