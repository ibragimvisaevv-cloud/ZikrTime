"""Ephemeral test target only. Do not fetch any media or change production source."""
from pathlib import Path
import xml.etree.ElementTree as ET
ET.register_namespace("android","http://schemas.android.com/apk/res/android")
ET.register_namespace("tools","http://schemas.android.com/tools")
path=Path("app/src/main/AndroidManifest.xml")
doc=ET.parse(path); node=doc.getroot()
key="{http://schemas.android.com/apk/res/android}name"
for tag in list(node):
    if tag.attrib.get(key)=="android.permission.INTERNET":node.remove(tag)
node.insert(0,ET.Element('uses-permission',{key:'android.permission.INTERNET','{http://schemas.android.com/tools}node':'remove'}))
doc.write(path,encoding='utf-8')
