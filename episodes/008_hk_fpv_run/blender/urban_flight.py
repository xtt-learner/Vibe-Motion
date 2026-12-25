"""An exact 840-frame cinematic schedule; geometry is planned offline, never retimed."""
import json
import math
from pathlib import Path
import numpy as np

FLIGHT_CONFIG = dict(frames=840, fps=30, duration_sec=28., shutter=.15,
                     clearance_m=22., bank_limit_deg=36., rotation_sigma=5.,
                     stills=[45,115,280])


def smooth(u):
    u=np.clip(u,0,1)
    return u*u*u*(10+u*(-15+6*u))


def heading_transition(start,end,progress):
    """Choose the yaw branch once for a maneuver, never from a moving look-at."""
    delta=math.atan2(math.sin(end-start),math.cos(end-start))
    return start+delta*smooth(progress)


def hermite(keys, frames):
    """Monotone component interpolation avoids overshooting crown and floor levels."""
    times=np.array([v[0] for v in keys],float)
    values=np.array([v[1] for v in keys],float)
    slopes=np.diff(values,axis=0)/np.diff(times)[:,None]
    tangent=np.zeros_like(values)
    for i in range(1,len(values)-1):
        a,b=slopes[i-1],slopes[i]
        mask=a*b>0
        tangent[i,mask]=2*a[mask]*b[mask]/(a[mask]+b[mask])
    index=np.clip(np.searchsorted(times,frames)-1,0,len(times)-2)
    width=times[index+1]-times[index]
    u=(np.asarray(frames)-times[index])/width
    return ((2*u**3-3*u**2+1)[:,None]*values[index]
            +(u**3-2*u**2+u)[:,None]*width[:,None]*tangent[index]
            +(-2*u**3+3*u**2)[:,None]*values[index+1]
            +(u**3-u**2)[:,None]*width[:,None]*tangent[index+1])


def corridor(points, count, head=.065, tail=.075):
    points=np.asarray(points,float)
    arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
    time=np.linspace(0,1,2001)
    speed=smooth(time/head)*smooth((1-time)/tail)
    progress=np.r_[0,np.cumsum((speed[1:]+speed[:-1])/2)]
    progress/=progress[-1]
    distance=np.interp(np.linspace(0,1,count),time,progress)*arc[-1]
    return np.stack([np.interp(distance,arc,points[:,axis]) for axis in range(3)],axis=1)


def build_motion(route_path=None):
    cached=Path(__file__).with_name('spiral_motion.npz')
    if cached.exists():
        values=np.load(cached)
        positions=values['positions'].copy()
        f=np.arange(1,841)
        gate=smooth((f-565)/30)*(1-smooth((f-650)/25))
        push=70*gate
        positions[:,2]+=120*gate
        positions[:,1]+=push
        assert np.array_equal(positions[:560],values['positions'][:560])
        return positions,dict(frames=840,fps=30,duration_sec=28.,stills=[45,115,280],phases=dict(locked=[1,195],entry=[196,229],spiral=[230,355],dive=[356,450],west=[451,645],turn=[646,740],finish=[741,840]),timing_policy='Frozen opening; global C2 positive-speed motion')
    route_path=Path(route_path or Path(__file__).with_name('urban_route.json'))
    route=json.loads(route_path.read_text(encoding='utf-8'))
    p=np.empty((840,3),float)
    p[:240]=corridor(route['approach']['points'],240)
    start=p[239].copy()
    u=np.linspace(0,1,71)
    p[239:310]=start+smooth(u)[:,None]*(np.array((230.,155.,445.))-start)
    p[309:355]=hermite([(310,(230,155,445)),(325,(180,210,466)),
        (335,(110,225,470)),(345,(55,240,464)),(355,(32,240,450))],np.arange(310,356))
    base=np.array(route['west']['points'][0],float)
    p[354:415]=hermite([(355,(32,240,450)),(375,(32,240,335)),
        (395,(32,240,170)),(405,(31,240,110)),(415,base)],np.arange(355,416))
    p[414:645]=corridor(route['west']['points'],231,head=.075,tail=.12)
    start=p[644].copy()
    end=np.array((-3436.27553483,422.55106966,165.))
    controls=np.array([start,start+(-85,0,15),
        (start[0]-210,start[1]+110,115),(start[0]-210,end[1]-80,150),
        end+(-85,0,0),end])
    u=np.linspace(0,1,111)
    turn=np.zeros((111,3))
    for i,value in enumerate(controls):
        turn+=math.comb(5,i)*(u**i*(1-u)**(5-i))[:,None]*value
    turn[:,2]=start[2]+(165-start[2])*smooth(u)
    p[644:755]=turn
    final=np.array((-3418.04800534,451.66483441,185.))
    u=np.linspace(0,1,86)
    p[754:840]=end+smooth(u)[:,None]*(final-end)
    meta=dict(frames=840,fps=30,duration_sec=28.,stills=[1,335,540,820],
        phases=dict(approach=[1,240],climb=[241,310],crown=[311,355],
                    dive=[356,435],west=[436,645],turn=[646,755],finish=[756,840]),
        path_length_m=round(float(np.linalg.norm(np.diff(p,axis=0),axis=1).sum()),3),
        timing_policy='Fixed cinematic frames; no gravity or bank-based duration extension')
    assert p.shape==(840,3) and np.isfinite(p).all()
    return p,meta
