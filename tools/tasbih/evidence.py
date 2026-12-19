from pathlib import Path
import numpy as np
import base64,zlib,hashlib,time,io,zipfile,subprocess,json
root=Path("checks")
for movie in root.glob("*.mp4"):
 if not movie.name in ("guest-audio.mp4","gesture.mp4","rapid.mp4","count-audio.mp4","mute-audio.mp4"): continue
 try:
  def decoded(crop):
   d=subprocess.check_output(["ffmpeg","-v","error","-i",movie,"-an","-vf","fps=30:start_time=0,scale=360:640,crop="+crop+",format=gray","-f","rawvideo","-"])
   w,h=[int(z) for z in crop.split(':')[:2]]
   return np.frombuffer(d,dtype=np.uint8).reshape(-1,w*h)
  region=decoded("54:31:153:411")
  masks=region>204
  bead=decoded("178:46:91:328")
  diffs=np.abs(np.diff(bead.astype(np.float32),axis=0)).mean(axis=1)
  active=[];reference=masks[0]
  for i in range(1,len(masks)-1):
   if np.sum(reference!=masks[i])>15 and np.sum(reference!=masks[i+1])>15:
    active.append(round(i/30,3));reference=masks[i+1]
  summary={"file":movie.name,"sampled_30fps":len(masks),"duration":round(len(masks)/30,3),"number_change_s":active,"last_strand_change_s":round(float(np.max(np.where(diffs>1.3)[0]+1)/30),3) if np.any(diffs>1.3) else 0,"strand_motion_frames":int(np.sum(diffs>1.3))}
  print("FRAME_QA",json.dumps(summary))
  (movie.with_suffix(".frames.json")).write_text(json.dumps(summary,indent=2))
  np.savetxt(movie.with_suffix('.frames.csv'),np.stack([np.arange(len(masks)),masks.sum(axis=1),np.r_[0,diffs]],axis=1),delimiter=",",fmt=["%d","%d","%.3f"],header="frame_at_30fps,lit_numeral_pixels,average_strand_delta",comments="")
 except Exception as e:print("FRAME_FAIL",e)
pack=io.BytesIO()
with zipfile.ZipFile(pack,'w',compression=zipfile.ZIP_DEFLATED) as z:
 for f in sorted(root.glob('*')):
  if f.suffix in (".json",".csv",".xml") or f.name in ['frames.txt','gfxinfo.txt','memory.txt','crashes.txt']:
   z.write(f,f.name)
  if f.suffix=='.png' and (f.stem>='10' or f.stem=='failure'):
   try:
    jpg=subprocess.check_output(['ffmpeg','-v','error','-i',f,'-vf','scale=404:-2','-frames:v','1','-q:v','4','-f','mjpeg','pipe:1'])
    z.writestr(f.stem+'.jpg',jpg)
   except Exception as e: print("ENCODE_FAIL",e)
b=pack.getvalue()
print("ARCHIVE",len(b),hashlib.sha256(b).hexdigest())
enc=base64.b64encode(b).decode()
for i in range(0,len(enc),4700):
 print("PART"+str(i).zfill(8)+"_"+enc[i:i+4700])