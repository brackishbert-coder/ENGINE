import json, zipfile, hashlib, cv2, os, numpy as np
from pathlib import Path
P=Path(__file__).resolve().parent; O=P
with zipfile.ZipFile(P/'PawnE_Seed314_Queue_Mod_V2_Only.zip') as z:
 q=json.loads(z.read('CHARACTER_QUESTION_QUEUES_V2.json'))
(O/'queues.json').write_text(json.dumps(q,indent=2))
art=[P/'B98176B2-BA9B-42EE-909F-80F024A63D37(20261122-020727).jpeg',P/'94C773C0-E585-49AE-9881-5F6E237B335E(20261122-020727).jpeg',P/'ADFD0AEF-6036-4661-A2E0-D090A6039375(20261122-020728).jpeg']
# vectorize selected foreground brushstroke color masks from paintings, not background photos
strokes=[]
for i,path in enumerate(art):
 im=cv2.imread(str(path)); h,w=im.shape[:2]
 if i==0: roi=im[int(h*.37):int(h*.92),int(w*.05):int(w*.95)]
 elif i==1:roi=im[int(h*.18):int(h*.90),int(w*.07):int(w*.95)]
 else:roi=im[int(h*.18):int(h*.90),int(w*.03):int(w*.98)]
 hsv=cv2.cvtColor(roi,cv2.COLOR_BGR2HSV)
 # colored marker paint: yellow, green, blue, orange, pink; saturation threshold
 mask=cv2.inRange(hsv,(30,75,40),(179,255,255))
 # include warm orange and yellow hue <30
 low=cv2.inRange(hsv,(0,65,40),(30,255,255)); mask|=low
 # downsample; outlines of brush masks
 hh,ww=mask.shape
 scale=.3
 mask=cv2.resize(mask,(int(ww*scale),int(hh*scale)),interpolation=cv2.INTER_AREA)
 _,mask=cv2.threshold(mask,95,255,cv2.THRESH_BINARY)
 cs,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
 cs=sorted(cs,key=cv2.contourArea,reverse=True)
 img_strokes=[]
 for c in cs[:36]:
  area=cv2.contourArea(c)
  if area<15:continue
  approx=cv2.approxPolyDP(c,1.5,True).reshape(-1,2)
  if len(approx)<3:continue
  points=[(round(float(x)/(mask.shape[1])*85,2),round(float(y)/(mask.shape[0])*90,2)) for x,y in approx]
  if max(x for x,y in points)-min(x for x,y in points)<2:continue
  img_strokes.append(points+[points[0]])
 strokes.append(img_strokes[:25]);print('art',i,len(img_strokes))
(O/'art_strokes.json').write_text(json.dumps(strokes))
# edge density features from six structural inputs; these influence exchanges, never treated as semantic transcription
structure=[P/'wake up(2).bmp',P/'wake up again(1).bmp',P/'whatIsLove(2).jpg',P/'Welcome to the layer one dungon...     [thunder CRACK! {POW...Ka...POW}]....bmp',P/'tykjg...(1).bmp',P/'well welll welll now that went over welll well well.bmp']
features=[]
for path in structure:
 im=cv2.imread(str(path),0)
 if im is None:raise FileNotFoundError(path)
 im=cv2.resize(im,(180,120))
 edges=cv2.Canny(im,80,160)
 density=float((edges>0).mean())
 features.append({'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'edge_density':round(density,5)})
(O/'structure_features.json').write_text(json.dumps(features,indent=2))
print('questions',len(q['questions']))
