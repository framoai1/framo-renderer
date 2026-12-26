import struct
class Font:
  def __init__(s,path):
    d=open(path,'rb').read(); s.d=d
    n=struct.unpack('>H',d[4:6])[0]; T={}
    for i in range(n):
      tag,cs,off,ln=struct.unpack('>4sIII',d[12+16*i:28+16*i]); T[tag.decode()]=(off,ln)
    s.upem=struct.unpack('>H',d[T['head'][0]+18:T['head'][0]+20])[0]
    hh=T['hhea'][0]; nh=struct.unpack('>H',d[hh+34:hh+36])[0]
    s.asc,s.desc=struct.unpack('>hh',d[hh+4:hh+8])
    hm=T['hmtx'][0]; s.adv=[struct.unpack('>H',d[hm+4*i:hm+4*i+2])[0] for i in range(nh)]
    cm=T['cmap'][0]; nt=struct.unpack('>H',d[cm+2:cm+4])[0]; s.map={}
    for i in range(nt):
      pid,eid,off=struct.unpack('>HHI',d[cm+4+8*i:cm+12+8*i]); o=cm+off
      fmt=struct.unpack('>H',d[o:o+2])[0]
      if fmt==4 and pid in (0,3):
        sc=struct.unpack('>H',d[o+6:o+8])[0]//2
        ends=struct.unpack('>%dH'%sc,d[o+14:o+14+2*sc]); b=o+16+2*sc
        starts=struct.unpack('>%dH'%sc,d[b:b+2*sc]); b2=b+2*sc
        deltas=struct.unpack('>%dh'%sc,d[b2:b2+2*sc]); b3=b2+2*sc
        ros=struct.unpack('>%dH'%sc,d[b3:b3+2*sc])
        for k in range(sc):
          for c in range(starts[k],ends[k]+1):
            if c==0xFFFF: continue
            if ros[k]==0: g=(c+deltas[k])&0xFFFF
            else:
              a=b3+2*k+ros[k]+2*(c-starts[k]); g=struct.unpack('>H',d[a:a+2])[0]
              if g: g=(g+deltas[k])&0xFFFF
            s.map.setdefault(c,g)
  def width(s,t,fs):
    w=0
    for ch in t:
      g=s.map.get(ord(ch),0); w+=s.adv[min(g,len(s.adv)-1)]
    return w*fs/s.upem
