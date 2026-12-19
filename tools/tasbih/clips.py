from pathlib import Path
import base64,hashlib,io,json,subprocess,zipfile
root=Path("downloaded")
p=io.BytesIO()
info=[]
with zipfile.ZipFile(p,"w",compression=zipfile.ZIP_STORED) as z:
 for phase,filename,start,duration in [
   ("before","gesture",13,9.3),("after","gesture",13,9.6),("after","rapid",0,8),
   ("media","arrival",0,8),("media","count-audio",0,9),("media","mute-audio",0,9)]:
  src=root/phase/(filename+".mp4")
  if not src.is_file():continue
  label=phase+"-"+filename+".mp4"
  command=["ffmpeg","-v","error","-nostdin","-y","-ss",str(start),"-i",src,"-t",str(duration),"-an","-vf","scale=360:640:flags=area","-pix_fmt","yuv420p","-c:v","libx264","-preset","slow","-crf","25","-movflags","+faststart",label]
  subprocess.run(command,check=True)
  z.write(label,label)
  info.append(dict(file=label,bytes=Path(label).stat().st_size,from_seconds=start,to_seconds=start+duration,source=str(src),source_sha256=hashlib.sha256(src.read_bytes()).hexdigest()))
 print("CLIPS",json.dumps(info))
 z.writestr("clips.json",json.dumps(info,indent=2))
b=p.getvalue()
print("ARCHIVE",len(b),hashlib.sha256(b).hexdigest())
enc=base64.b64encode(b).decode()
for i in range(0,len(enc),4700):
 print("PART"+str(i).zfill(8)+"_"+enc[i:i+4700])
