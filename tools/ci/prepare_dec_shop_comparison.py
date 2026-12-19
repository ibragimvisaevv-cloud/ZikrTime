"""Temporary emulator inputs only. No INTERNET permission, no upload transport, no remote contacts."""
from pathlib import Path
import json,re,shutil

app=Path('app/src')
manifest=app/'main/AndroidManifest.xml'
s=manifest.read_text()
find='<uses-permission android:name="android.permission.INTERNET" />'
assert s.count(find)==1
manifest.write_text(s.replace(find,'<uses-permission android:name="android.permission.INTERNET" tools:node="remove" />'))
k=app/'main/java/com/zikrtime/app'
reviews=k/'data/Reviews.kt'
pre=reviews.read_text().split('    private fun post(')[0]
assert 'if (BuildConfig.DEBUG) return SendResult.DEBUG_DISABLED' in pre
out=pre+'''    private fun post(form: Upload, file: ByteArray, receipt: String): Int =
        error("No POST transport in the QA build")
}
'''
assert "openConnection" not in out
reviews.write_text(out)
(k/'data/Net.kt').write_text('''package com.zikrtime.app.data
// No HTTP implementation in this fixture. A repeated request reads a local in-memory response.
object Net {
    data class Response(val text: String, val etag: String?)
    private var calls = 0
    fun getIfChanged(url: String, etag: String?): Response? {
        if (url.endsWith("/catalog.json")) {
            calls++
            when (Store.getRaw("fixture_mode")) {
                "broken" -> return Response("{}", "partial")
                "recover" -> if (calls > 1) {
                    Thread.sleep(700)
                    return Response(requireNotNull(Store.getRaw("fixture_body")), "catalog-recovered")
                }
                "corrupt" -> {
                    check(etag.isNullOrEmpty())
                    return Response(requireNotNull(Store.getRaw("fixture_body")), "replacement")
                }
            }
        }
        throw java.io.IOException("No Internet transport in the QA build")
    }
}
''')
contact=k/'ui/ShopScreens.kt'
s=contact.read_text()
s=s.replace("context.startActivity(link)",'error("Merchant link disabled in local fixture")')
s=s.replace('context.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + seller.phone)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))', 'error("No external dialer")')
s=s[:s.index('private fun open(context: Context, url: String')]+'''private fun open(context: Context, url: String, action: String = Intent.ACTION_VIEW) {
    error("No external intents in local tests")
}

'''+s[s.index('private fun openTelegram('):]
assert 'startActivity(' not in s
contact.write_text(s)
data=Path("seed/acceptance")
cat=json.loads((data/'catalog.json').read_text())
assert len(cat["sellers"])==1 and len(cat["products"])==1
assets=app/'debug/assets/qa/verified'
photos=[cat['sellers'][0]['logo'],*cat['products'][0]['images']]
raw=json.dumps(cat,ensure_ascii=False)
for link in photos:
    assert link.startswith("https://storage.yandexcloud.net/zikrtime-shop/img/")
    path=link.split("zikrtime-shop/")[1]
    assert re.fullmatch(r'img/[a-zA-Z0-9]+/[a-zA-Z0-9]+\.jpg',path)
    dest=assets/path
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(data/path,dest)
    raw=raw.replace(link,'asset:qa/verified/'+path)
Path('seed/fixture.json').write_text(raw)
print('NO external transport. Seeded published catalog photos',len(photos))
