# Slide timing for every brand. usage: python3 timing.py <rv|fl|mb> <DUR 27|25> <durs|tim|panels>
# 27 s (from Dec 14): +1 s on the text slide right after the opening question, +1 s on the last slide
# before Follow Us, Follow Us = last slide, exactly 1 s, in EVERY brand (FactLoop included).
#  rv (MV/WL, hard cuts) 27 s: panels 0..6 = question, ANSWER(+1), heading, tip1, tip2, LAST LINE(+1), FOLLOW US(1 s)
#     (the old 'NOW YOU KNOW' loop panel 7 is dropped in 27 s mode)
#  fl/mb (crossfades)   27 s: panels 0..7 = hook, question, ANSWER(+1), heading, tip1, tip2, LAST LINE(+1), FOLLOW US(1 s)
#     "T:d" = panel k+1 starts fading in at T seconds over d seconds.
import sys
mode,dur,what=sys.argv[1],int(float(sys.argv[2])),sys.argv[3]
T={('rv',27):None,('rv',25):None,
 ('fl',27):"1.3:0.8,5.0:0.7,9.5:0.7,13.0:0.7,16.5:0.7,20.5:0.7,26.0:0.3",
 ('mb',27):"1.3:0.8,4.8:0.7,8.8:0.7,12.3:0.7,15.7:0.7,19.1:0.7,26.0:0.3",
 ('fl',25):"1.3:0.8,4.5:0.7,8.0:0.7,11.0:0.7,14.0:0.7,17.5:0.7,22.0:0.6",
 ('mb',25):"1.3:0.8,4.3:0.7,7.3:0.7,10.3:0.7,13.3:0.7,16.3:0.7,22.2:0.6"}
if (mode,dur) not in T: sys.exit('unknown mode/DUR %s %s'%(mode,dur))
if mode=='rv':
    if dur==27: P=[0,1,2,3,4,5,6]; D=[4,5,4,4,4,5,1]
    else: P=list(range(8)); D=[3.125]*8
    assert abs(sum(D)-dur)<1e-6
    print(' '.join(map(str,P)) if what=='panels' else ' '.join('%.3f'%x for x in D))
else:
    tim=T[(mode,dur)]
    if what=='tim': print(tim)
    elif what=='panels': print('0 1 2 3 4 5 6 7')
    else:
        P=[tuple(map(float,x.split(':'))) for x in tim.split(',')];N=8;o=[]
        for k in range(N):
            s=0 if k==0 else P[k-1][0]; e=dur if k==N-1 else P[k][0]+P[k][1]; o.append('%.3f'%(e-s))
        print(' '.join(o))
