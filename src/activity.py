"""Activity mission points, separate from the five milestone rewards."""
import cv2 as cv
import numpy as np


def mission_button(frame,recognize):
    """Return (has pink outline, verified target) in 2048x1152 guide space."""
    roi=frame[823:958,342:1840]
    b,g,r=cv.split(roi)
    mask=((r>190)&(g<149)&(b>90)&(b<201)&(r.astype(int)-g>85)).astype(np.uint8)
    mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((3,3),np.uint8))
    candidates=[]
    for contour in cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]:
        x,y,w,h=cv.boundingRect(contour)
        if 125<=w<=430 and 45<=h<=82 and 2.3<=w/h<=7 and 44<=y+h//2<=87:
            # Hover leaves a pink rim around a white navigation button after a claim.
            core=roi[y+h//4:y+3*h//4,x+w//4:x+3*w//4]
            if (core.min(axis=2)>175).mean()>.50:
                cx,cy=342+x+w//2,823+y+h//2
                label=frame[cy-23:cy+23,cx-34:cx+34]
                words=recognize([label,255-label])[0]
                if len(words)==2 and all(word.strip()=="前往" and score>.50 for word,score in words):
                    continue
            candidates.append((x,y,w,h))
    if not candidates:
        return False,None
    if len(candidates)>4:
        return True,None
    # Multiple claims are safe only when each button maps to a complete card.
    candidates.sort()
    if len(candidates)>1:
        centers=[342+x+w//2 for x,y,w,h in candidates]
        if any(not 315<=b-a<=355 for a,b in zip(centers,centers[1:])):
            return True,None
    targets=[]
    for candidate in candidates:
        ok,target=_verify(frame,recognize,roi,mask,candidate,len(candidates)>1)
        if not target:
            return True,None
        targets.append(target)
    return True,targets[0]


def _verify(frame,recognize,roi,mask,candidate,multiple):
    x,y,w,h=candidate
    border=mask[y:y+h,x:x+w]
    if not .06<border.mean()<.40 or cv.countNonZero(border[:7])<w or cv.countNonZero(border[-7:])<w:
        return True,None
    inner=roi[y+h//6:y+h-h//6,x+h//2:x+w-h//2]
    # Live game uses pink text on a burgundy button, older skins use white.
    ib,ig,ir=cv.split(inner)
    pink=(ir>190)&(ig<149)&(ib>90)&(ib<201)&(ir.astype(int)-ig>85)
    ink=((inner.min(axis=2)>183)|pink).astype(np.uint8)
    u,v,cw,ch=cv.boundingRect(ink)
    if not (.24*h<ch<.62*h and 1.25<cw/ch<5 and abs(u+cw/2-inner.shape[1]/2)<.13*w):
        return True,None
    crop=inner[max(v-3,0):v+ch+3,max(u-3,0):u+cw+3]
    if pink.any():
        crop=cv.cvtColor(cv.normalize(crop[:,:,2],None,0,255,cv.NORM_MINMAX),cv.COLOR_GRAY2BGR)
    (a,p),(b,q)=recognize([crop,255-crop])[0]
    a,b=a.strip(),b.strip()
    if a!=b or a not in ("领取","一键领取"):
        return True,None
    target=(342+x+w//2,823+y+h//2)
    if multiple and (a!="领取" or not pink.any() or not 192<=w<=219):
        return True,None
    if multiple or min(p,q)<(.60 if a=="领取" else .69):
        # Short pink labels score lower. Require independent title and progress checks.
        cx,cy=target
        if not pink.any() or a!="领取" or min(p,q)<.49 or abs(cy-884)>5:
            return True,None
        progress=frame[770:806,cx-35:cx+34]
        readings=recognize([progress,255-progress])[0]
        if len(readings)!=2 or any(text.strip()!="1/1" or score<.62 for text,score in readings):
            return True,None
        if min(p,q)<.60:
            title=frame[680:718,cx-134:cx+139]
            readings=recognize([title,255-title])[0]
            if (len(readings)!=2 or readings[0][0].strip()!=readings[1][0].strip() or
                    any(text.strip() not in ("登录游戏","「一咖舍」收取1次方斯") or score<.70 for text,score in readings)):
                return True,None
    return True,target
