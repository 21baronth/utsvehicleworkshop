"""Preview-only driver rig. Offsets from the stock seated animation in cm."""
from math import sin, cos, radians, sqrt, dist, pi
from functools import lru_cache
from cabin_fit import translate, PELVIS

# Upper arm, elbow, hand, thigh, knee, ankle and ball of the foot.
# Sampled from skBase in car space. The head envelope is estimated from the neck.
BONES = (
    ((-8,-63.7,94.4),(25,-67.5,87.8),(50.75,-70.2,96.1),
     (4.62,-54.7,39.9),(43.96,-55.8,46.6),(78.4,-61.5,32.4),(87.4,-60.5,39.2)),
    ((-8.05,-25.5,94.3),(25.05,-21.8,87.6),(50.71,-18.96,95.91),
     (4.63,-34.9,39.8),(43.97,-33.7,46.53),(79.23,-33.2,33.14),(87.82,-32.68,40.44)))
NECK = (-6.66,-44.58,100.56)
BLUE = '#62c7eb'
TEAL = '#61e1c2'
SKIN = '#ffcc88'


def bend(shoulder, elbow, target, wrist):
    """Two-link arm, conserving measured lengths up to full extension."""
    upper, fore = dist(shoulder,elbow), dist(elbow,wrist)
    axis = translate(target,(0,0,0),shoulder)
    length = sqrt(sum(v*v for v in axis))
    unit = [v/length for v in axis]
    reach = min(length,upper+fore)
    along = (upper**2-fore**2+reach**2)/(2*reach)
    old = translate(elbow,(0,0,0),shoulder)
    dot = sum(a*b for a,b in zip(old,unit))
    normal = [a-dot*b for a,b in zip(old,unit)]
    scale = sqrt(max(0,upper**2-along**2)/max(1e-8,sum(v*v for v in normal)))
    return ([a+b*along+c*scale for a,b,c in zip(shoulder,unit,normal)],
            [a+b*reach for a,b in zip(shoulder,unit)])


def pose(angle):
    """Independent of the wheel socket so misaligned grips remain visible."""
    lines = [[PELVIS, (0,-44.7,72.5), 25, BLUE],
             [(0,-44.7,72.5), NECK, 24, BLUE],
             [BONES[0][0], BONES[1][0], 14, BLUE],
             [NECK, (-4,-44.6,109), 11, SKIN],
             [(-4,-44.6,111), (-4,-44.6,121), 21, SKIN],
             [(4,-51,116), (4,-38,116), 5, '#28546a']]
    c, s = cos(radians(angle)), sin(radians(angle))
    for shoulder, elbow, wrist, hip, knee, ankle, toe in BONES:
        lateral = wrist[1]+44.58
        target = (wrist[0],-44.58+c*lateral,wrist[2]+s*lateral)
        joint, hand = bend(shoulder,elbow,target,wrist)
        lines.extend([[hip,knee,16,'#4d9abc'],[knee,ankle,12,'#4d9abc'],
                      [ankle,toe,11,'#294d62'],[shoulder,joint,11,TEAL],
                      [joint,hand,9,TEAL],[hand,translate(hand,(6.5,0,0)),8,SKIN]])
    return lines


@lru_cache(maxsize=1)
def frames():
    result = []
    for step in range(-12,13):
        angle = step*3
        arms = pose(angle)
        ring = [(-7.7,25.6*cos(i*pi/24),2.1+25.6*sin(i*pi/24)) for i in range(48)]
        spokes = [((-7.7,0,2.1),(-7.7,r*cos(radians(angle)),2.1+r*sin(radians(angle))),2,'#ffab52')
                  for r in (-25.6,25.6)]
        result.append(dict(body=arms,wheel=spokes,ring=ring if not step else []))
    return result
