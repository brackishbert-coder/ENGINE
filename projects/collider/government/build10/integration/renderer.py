"""Render participant-authored additions on a COPY of the official town map."""
from PIL import ImageDraw,ImageFont

def draw_pawne(picture, ledger, *, time, origin=(0,0)):
    out=picture.copy();draw=ImageDraw.Draw(out)
    ox,oy=origin
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',14)
    housings=((1110,1810),(1250,1810),(1390,1810))
    slots={0:'object',1:'path',2:'inside'}
    for event in ledger['participation']['events']:
        if event['offer']['time']<=time and event['change']:
            c=event['change'];a,b=c['a'],c['b'];slots[a],slots[b]=slots[b],slots[a]
    for n,(x,y) in enumerate(housings):
        x-=ox;y-=oy; identity=slots[n]
        col={'object':'#fbad59','path':'#5cdbdc','inside':'#f682a5'}[identity]
        draw.rounded_rectangle((x-38,y-27,x+38,y+27),radius=8,fill='#111523',outline=col,width=4)
        draw.text((x,y),{'object':'OBJ','path':'PATH','inside':'???'}[identity],font=font,fill=col,anchor='mm')
    for p in ledger['world_additions']:
        if not (p['starts_at']<=time<p['ends_at']):continue
        x,y=p['x']-ox,p['y']-oy; col='#f682a5'
        if p['kind']=='branch':
            draw.line([(x,y+90),(x,y),(x-65,y-75)],fill=col,width=9)
            draw.line([(x,y),(x+65,y-75)],fill=col,width=9)
            for a,b in [(x,y+90),(x-65,y-75),(x+65,y-75)]:draw.ellipse((a-9,b-9,a+9,b+9),fill=col)
        elif p['kind']=='ring':draw.ellipse((x-75,y-75,x+75,y+75),outline=col,width=8)
        else:draw.rectangle((x-40,y-40,x+40,y+40),outline=col,width=5)
    return out
