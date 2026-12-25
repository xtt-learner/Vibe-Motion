"""Blender camera choreography. Distances are scene metres, time is in frames."""
from bisect import bisect_right
from math import atan2, ceil, cos, exp, pi, radians, sin, tanh
import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree


def ease(t):
    t = max(0., min(1., t))
    return t*t*(3.-2.*t)


def spline(knots, t, ends=(None, None), monotone=False):
    """Local cubic Hermite / nonuniform Catmull-Rom. Monotone scalar timing uses harmonic slopes."""
    times, values = zip(*knots)
    i = max(0, min(len(knots)-2, bisect_right(times,t)-1))
    def slope(j):
        if j == 0 or j == len(times)-1:
            return ends[0 if j==0 else 1] if ends[0 if j==0 else 1] is not None else values[j]*0
        a = (values[j]-values[j-1])/(times[j]-times[j-1])
        b = (values[j+1]-values[j])/(times[j+1]-times[j])
        if monotone:
            return 2*a*b/(a+b) if a*b>0 else 0.
        return (a+b)*.5
    dt = times[i+1]-times[i]
    u = max(0., min(1., (t-times[i])/dt))
    return (values[i]*(1-ease(u)) + values[i+1]*ease(u)
            + slope(i)*(dt*u*(1-u)**2) - slope(i+1)*(dt*u*u*(1-u)))


def sample_flight_path(cfg, count):
    """Independent pace map, approach spline, analytic helix, and exit spline."""
    orbit = cfg["orbit"]
    start, end = orbit["interval"]
    center = Vector(orbit["center"])
    def helix(t):
        progress = spline(orbit["phase"], t, ends=orbit["phase_slopes"], monotone=True)
        angle = radians(orbit["azimuth"])+2*pi*progress
        u = (t-start)/(end-start)
        radius = orbit["radius"]+orbit["wobble"]*sin(2*pi*u)*sin(angle*2)
        z = orbit["heights"][0]+(orbit["heights"][1]-orbit["heights"][0])*ease(u)
        if "radius_by_angle" in orbit:
            radius=spline(orbit["radius_by_angle"],(angle*180/pi)%360,monotone=True)
        if "height_keys" in orbit:
            z=spline(orbit["height_keys"],t,monotone=True)
        for name, a,b in cfg["maneuvers"]:
            if name=="power_loop" and a<t<b:
                phase = 2*pi*ease((t-a)/(b-a))
                z += orbit["loop_radius"]*(1.-cos(phase))
                radius += orbit["loop_radius"]*sin(phase)
        return center+Vector((radius*cos(angle),radius*sin(angle),z))
    # One-sided derivatives match even with nonuniform orbit timing.
    eps=.05
    before=[(f,Vector(p)) for f,p in cfg["approach"]]+[(start,helix(start))]
    after=[(end,helix(end))]+[(f,Vector(p)) for f,p in cfg["exit"]]
    v0=(helix(start+eps)-helix(start))/eps
    v1=(helix(end)-helix(end-eps))/eps
    path=[]
    for f in range(1,count+1):
        t=spline(cfg["pace"],f,monotone=True)
        if t<start: p=spline(before,t,(None,v0))
        elif t>end: p=spline(after,t,(v1,None))
        else: p=helix(t)
        path.append(p)
    return path


def scene_bvh(objects, query_hulls=None, query_radius=100.):
    """Evaluate modifiers and object transforms. Use the same surfaces as the image."""
    graph=bpy.context.evaluated_depsgraph_get()
    verts,faces=[],[]
    if query_hulls is not None:
        # Conservative XY cells cover each cubic's entire control hull plus
        # query_radius. Excluded triangles are therefore farther than the cap.
        import numpy as np
        cell=128.
        hulls=np.asarray(query_hulls)
        lo=np.floor((hulls.min(axis=1)[:,:2]-query_radius)/cell).astype(int)
        hi=np.floor((hulls.max(axis=1)[:,:2]+query_radius)/cell).astype(int)
        origin=lo.min(axis=0);extent=hi.max(axis=0)-origin+1
        active=np.zeros(tuple(extent),dtype=np.int32)
        for a,b in zip(lo-origin,hi-origin):active[a[0]:b[0]+1,a[1]:b[1]+1]=1
        summed=np.pad(active,((1,0),(1,0))).cumsum(0).cumsum(1)
    for obj in objects:
        ev=obj.evaluated_get(graph)
        mesh=ev.to_mesh()
        try:
            mesh.calc_loop_triangles()
            if query_hulls is None:
                offset=len(verts)
                verts.extend(ev.matrix_world @ v.co for v in mesh.vertices)
                faces.extend(tuple(offset+i for i in t.vertices) for t in mesh.loop_triangles)
            else:
                xyz=np.empty(len(mesh.vertices)*3,dtype=np.float32)
                mesh.vertices.foreach_get('co',xyz);xyz=xyz.reshape(-1,3)
                matrix=np.asarray(ev.matrix_world)
                xyz=xyz@matrix[:3,:3].T+matrix[:3,3]
                tri=np.empty(len(mesh.loop_triangles)*3,dtype=np.int32)
                mesh.loop_triangles.foreach_get('vertices',tri);tri=tri.reshape(-1,3)
                xy=xyz[tri,:2]
                a=np.floor(xy.min(axis=1)/cell).astype(int)-origin
                b=np.floor(xy.max(axis=1)/cell).astype(int)-origin+1
                a=np.clip(a,0,extent);b=np.clip(b,0,extent)
                keep=(summed[b[:,0],b[:,1]]-summed[a[:,0],b[:,1]]-summed[b[:,0],a[:,1]]+summed[a[:,0],a[:,1]])>0
                tri=tri[keep]
                if not len(tri):continue
                used,inverse=np.unique(tri,return_inverse=True)
                offset=len(verts)
                verts.extend(map(tuple,xyz[used]))
                faces.extend(map(tuple,inverse.reshape(-1,3)+offset))
        finally:
            ev.to_mesh_clear()
    if not faces: raise ValueError("Camera clearance requires obstacle geometry")
    roof=max(p[2] for p in verts)+1000
    tree=BVHTree.FromPolygons(verts,faces,all_triangles=True)
    if tree is None:raise MemoryError('Unable to allocate safety BVH')
    if query_hulls is not None:print('[BOUNDED SAFETY BVH]',len(verts),'vertices',len(faces),'triangles; excluded surfaces beyond',query_radius,'m',flush=True)
    return tree,roof


def apply_bvh_collision_guard(positions, obstacles, min_clearance_m=12., min_z=8.,
                              clearance_windows=(), audit_windows=()):
    """Correct the baked linear camera track, including its shutter subframes.

    Distance to a surface is 1-Lipschitz. A segment sampled with spacing h has
    clearance >= min(sample distances) - h/2. Starting in the exterior and
    certifying every segment also rules out crossing a thin or open facade.
    """
    bvh, sky=scene_bvh(obstacles)
    pts=[Vector(p) for p in positions]
    original=[p.copy() for p in pts]
    thresholds=[max([min_clearance_m]+[distance for start,end,distance in clearance_windows
                    if start<=i+2 and i+1<=end]) for i in range(len(pts)-1)]
    up=Vector((0,0,1))
    margin=1.
    def rooftop(p):
        hit=bvh.ray_cast(Vector((p.x,p.y,sky)),-up)[0]
        return hit.z if hit is not None else min_z-min_clearance_m
    pts[0].z=max(pts[0].z,rooftop(pts[0])+min_clearance_m+margin)
    def nearest(p):
        surface,normal,_,d=bvh.find_nearest(p)
        return surface,normal,d
    def samples():
        for i,(a,b) in enumerate(zip(pts,pts[1:])):
            length=(b-a).length
            # Tighten the estimate near the clearance threshold only.
            n=max(1,ceil(length/2.0))
            for j in range(n+1):
                yield i,a.lerp(b,j/n),length/(2*n)
    for attempt in range(32):
        pushes=[Vector((0,0,0)) for _ in pts]
        lower=float("inf")
        segment_bounds=[float("inf")]*(len(pts)-1)
        measures=0
        for i,p,err in samples():
            surface,normal,d=nearest(p)
            lower=min(lower,d-err)
            segment_bounds[i]=min(segment_bounds[i],d-err)
            clearance=thresholds[i]
            measures+=1
            inside=(p-surface).dot(normal)<-.001
            if attempt==0 and inside and clearance>min_clearance_m:
                # An open photogrammetric facade can have reversed normals.
                # An unobstructed vertical ray to the outside resolves that ambiguity.
                inside=rooftop(p)>=p.z
            if d-err>=clearance and p.z>=min_z and not (attempt==0 and inside):
                continue
            delta=normal*(clearance+margin+err-(p-surface).dot(normal))
            if attempt>=4 or inside and delta.length>35:
                # Above a facade's outer edge, a vertical ray at p misses the
                # very roof we need. Probe both sides of the closest surface.
                tops=[rooftop(surface+Vector((x,y,0))) for x,y in
                      ((0,0),(.4,0),(-.4,0),(0,.4),(0,-.4))]
                height=max(rooftop(p),*tops)+clearance+2*margin
                if attempt>=12:
                    height=max(height,p.z+max(15.,min_clearance_m))
                delta=up*max(2.,height-p.z)
            delta.z=max(delta.z,min_z+.01-p.z)
            for k in (i,i+1):
                if delta.length>pushes[k].length: pushes[k]=delta.copy()
        if all(d>=goal for d,goal in zip(segment_bounds,thresholds)) and min(p.z for p in pts)>=min_z and not any(v.length>.001 for v in pushes):
            # The first point must retain a verified escape to the exterior.
            if rooftop(pts[0])>=pts[0].z: raise RuntimeError("First camera point has no clear sky reference")
            edits=[(p-o).length for p,o in zip(pts,original)]
            report=dict(frames=len(pts),corrected_frames=sum(x>.001 for x in edits),max_shift_m=round(max(edits),3),
                min_frame_distance_m=round(min(nearest(p)[2] for p in pts),4),continuous_lower_bound_m=round(lower,4),
                min_z_m=round(min(p.z for p in pts),3),checks=measures,iterations=attempt)
            print("[FPV BVH]",report,flush=True)
            for start,end in audit_windows:
                zs=[p.z for p in pts[start-1:end]]
                print(f"[FPV interval] {start}-{end} continuous={min(segment_bounds[start-1:end-1]):.3f} "
                      f"height={min(zs):.2f}..{max(zs):.2f}",flush=True)
            return pts,report
        # Gaussian convolution of correction only; preserve the untouched path.
        for i,p in enumerate(pts):
            neighbors=[(pushes[j],exp(-.5*((j-i)/2.0)**2)) for j in range(max(0,i-5),min(len(pts),i+6))]
            smoothed=sum((v*w for v,w in neighbors),Vector((0,0,0)))/sum(w for _,w in neighbors)
            move=pushes[i]*.7+smoothed*.55
            if attempt>=4: move.z=max(move.z,pushes[i].z)
            if attempt>=4:
                for j in range(max(0,i-10),min(len(pts),i+11)):
                    move.z=max(move.z,pushes[j].z*exp(-.5*((i-j)/3.5)**2))
            p+=move
            p.z=max(p.z,min_z)
    raise RuntimeError(f"Unresolved camera clearance after 32 passes: {lower:.2f} m")


def animate_fpv_flight(camera, path, cfg):
    """Bake Blender optical-axis orientations separately from the collision-checked path."""
    camera.rotation_mode="QUATERNION"
    n=len(path)
    prev=None
    target=Vector(cfg["orbit"]["center"])
    ref=Vector(cfg["ending_direction"]).normalized()
    lens_min,lens_base,lens_max=cfg["lenses_mm"]
    for i,p in enumerate(path):
        f=i+1
        back=path[max(0,i-cfg["lookahead"])]
        ahead=path[min(n-1,i+cfg["lookahead"])]
        d=(ahead-back).normalized()
        settle=ease((f-cfg["settle"][0])/(cfg["settle"][1]-cfg["settle"][0]))
        d=d.lerp(ref,settle).normalized()
        lock_in,full,release,lock_out=cfg["target_lock"]
        lock=ease((f-lock_in)/(full-lock_in))*(1.-ease((f-release)/(lock_out-release)))
        ox,oy=cfg.get("target_offset_xy",(0.,0.))
        if "reframe" in cfg:
            first,hold,release_at,last=cfg["reframe"]["interval"]
            weight=ease((f-first)/(hold-first))*(1-ease((f-release_at)/(last-release_at)))
            x,y=cfg["reframe"]["offset_xy"]
            ox+=(x-ox)*weight
            oy+=(y-oy)*weight
        focus=Vector((target.x+ox,target.y+oy,p.z*cfg["target_height_ratio"]+cfg["target_height_offset"]))
        d=d.lerp((focus-p).normalized(),lock).normalized()
        u,v=p-back,ahead-p
        angle=atan2(u.x*v.y-u.y*v.x,u.x*v.x+u.y*v.y)
        bank=-radians(cfg["bank_limit"])*tanh(angle*cfg["bank_gain"])*(1-lock)*(1-settle)
        roll=pitch=0.
        for kind,a,b in cfg["maneuvers"]:
            phase=(f-a)/(b-a)
            if not 0<phase<1: continue
            if kind=="barrel_roll":
                if cfg.get("barrel_ramp"):
                    ramp=cfg["barrel_ramp"]
                    edge=min(phase,1-phase)
                    arc=(edge-ramp/2 if edge>=ramp else
                         (edge-ramp/pi*sin(pi*edge/ramp))/2)/(1-ramp)
                    roll+=2*pi*(arc if phase<.5 else 1-arc)
                    tilt=ease(edge/ramp)
                    bank*=1-tilt
                    d.z+=(cfg["barrel_view_slope"]-d.z)*tilt
                    d.normalize()
                else:
                    roll+=2*pi*ease(phase)
            elif kind=="inverted_fly": roll+=pi*ease(phase/.12)*ease((1-phase)/.12)
            elif kind=="split_s":
                roll+=pi*ease(phase/.52)*ease((1-phase)/.38)
                pitch-=radians(cfg["split_pitch"])*sin(pi*phase)
            elif kind=="power_loop": pitch+=2*pi*ease(phase)
            else: raise ValueError(f"Unknown camera maneuver {kind}")
        roll+=radians(cfg["micro_deg"])*sin(f*1.71)*(1-settle)
        quat=d.to_track_quat("-Z","Y") @ Quaternion((0,0,1),bank+roll) @ Quaternion((1,0,0),pitch)
        if prev: quat.make_compatible(prev)
        prev=quat.copy()
        camera.location=p; camera.rotation_quaternion=quat
        camera.keyframe_insert(data_path="location",frame=f)
        camera.keyframe_insert(data_path="rotation_quaternion",frame=f)
        speed=(ahead-back).length/max(1,min(n-1,i+cfg["lookahead"])-max(0,i-cfg["lookahead"]))
        camera.data.lens=lens_base-(lens_base-lens_min)*ease(speed/cfg["lens_speed"])+(lens_max-lens_base)*lock
        if "orbit_lens_mm" in cfg:
            camera.data.lens+=(cfg["orbit_lens_mm"]-camera.data.lens)*lock
        if "ending_lens_mm" in cfg:
            camera.data.lens+=(cfg["ending_lens_mm"]-camera.data.lens)*settle
        camera.data.keyframe_insert(data_path="lens",frame=f)
    for obj in (camera,camera.data):
        for fc in obj.animation_data.action.fcurves:
            for key in fc.keyframe_points: key.interpolation="LINEAR"
    return camera

def gaussian_smooth(values, sigma=12.0):
    """Gaussian convolution of a complete frame track, with endpoint preservation."""
    import numpy as np
    data=np.asarray(values,dtype=float)
    radius=int(4*sigma)
    weights=np.exp(-.5*(np.arange(-radius,radius+1)/sigma)**2)
    weights/=weights.sum()
    padded=np.pad(data,((radius,radius),(0,0)),mode="edge")
    result=np.stack([np.convolve(padded[:,i],weights,mode="valid") for i in range(data.shape[1])],axis=1)
    time=np.arange(len(data))
    result+=(data[0]-result[0])*np.exp(-.5*(time/(sigma*1.7))**2)[:,None]
    result+=(data[-1]-result[-1])*np.exp(-.5*((len(data)-1-time)/(sigma*1.7))**2)[:,None]
    return result


def bake_cinematic_camera(camera, positions, rotations, lenses, sigma=12.0,
                          prefiltered_positions=False, action_interval=None, action_sigma=3.0):
    """Smooth positions and hemisphere-aligned unit quaternions, then bake C2 position curves."""
    import numpy as np
    points=np.asarray(positions,dtype=float) if prefiltered_positions else gaussian_smooth(positions,sigma)
    aligned=[]
    for value in rotations:
        q=Quaternion(value)
        if aligned:
            q.make_compatible(Quaternion(aligned[-1]))
        aligned.append(tuple(q))
    quaternions=gaussian_smooth(aligned,sigma)
    if action_interval is not None:
        frames=np.arange(1,len(points)+1)
        start,end=action_interval
        enter=np.clip((frames-start)/12.,0,1)
        leave=np.clip((end-frames)/12.,0,1)
        weight=(6*enter**5-15*enter**4+10*enter**3)*(6*leave**5-15*leave**4+10*leave**3)
        fast=gaussian_smooth(aligned,action_sigma)
        quaternions+=weight[:,None]*(fast-quaternions)
    quaternions/=np.linalg.norm(quaternions,axis=1)[:,None]
    camera.rotation_mode="QUATERNION"
    for i,(p,q,lens) in enumerate(zip(points,quaternions,lenses),1):
        camera.location=p
        camera.rotation_quaternion=q
        camera.data.lens=lens
        for field in ("location","rotation_quaternion"):
            camera.keyframe_insert(data_path=field,frame=i)
        camera.data.keyframe_insert(data_path="lens",frame=i)
    # Natural cubic spline second derivatives, solved by a tridiagonal sweep.
    count=len(points)
    rhs=6*np.diff(points,n=2,axis=0)
    diagonal=np.full(count-2,4.)
    for i in range(1,count-2):
        multiplier=1/diagonal[i-1]
        diagonal[i]-=multiplier
        rhs[i]-=rhs[i-1]*multiplier
    second=np.zeros_like(points)
    second[-2]=rhs[-1]/diagonal[-1]
    for i in range(count-4,-1,-1):
        second[i+1]=(rhs[i]-second[i+2])/diagonal[i]
    velocity=np.zeros_like(points)
    velocity[:-1]=np.diff(points,axis=0)-(2*second[:-1]+second[1:])/6
    velocity[-1]=points[-1]-points[-2]+(second[-2]+2*second[-1])/6
    for curve in camera.animation_data.action.fcurves:
        for i,key in enumerate(curve.keyframe_points):
            if curve.data_path=="location":
                tangent=velocity[i,curve.array_index]/3
                key.interpolation="BEZIER"
                key.handle_left_type=key.handle_right_type="FREE"
                key.handle_left=(i+1-1/3,key.co.y-tangent)
                key.handle_right=(i+1+1/3,key.co.y+tangent)
            else:
                key.interpolation="BEZIER"
                key.handle_left_type=key.handle_right_type="AUTO"
    for curve in camera.data.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation="BEZIER"
            key.handle_left_type=key.handle_right_type="AUTO_CLAMPED"
    return points,velocity,second


def audit_cinematic_track(camera, obstacles, positions, velocity, second, fps=30, clearance=45.,
                          audit_windows=()):
    """Certify the actual cubic camera curve without changing a waypoint."""
    import numpy as np
    p=np.asarray(positions);v=np.asarray(velocity)
    hulls=np.stack((p[:-1],p[:-1]+v[:-1]/3,p[1:]-v[1:]/3,p[1:]),axis=1)
    bvh,_=scene_bvh(obstacles,query_hulls=hulls,query_radius=100.)
    count=len(positions)
    lower=float("inf")
    checks=0
    closest_frame=1.
    closest_position=None
    segment_bounds=[]
    for i in range(count-1):
        segment_min=float("inf")
        p0,p3=Vector(positions[i]),Vector(positions[i+1])
        p1=p0+Vector(velocity[i])/3
        p2=p3-Vector(velocity[i+1])/3
        # A cubic's derivative lies in the convex hull of these control differences.
        speed_bound=3*max((p1-p0).length,(p2-p1).length,(p3-p2).length)
        steps=max(2,ceil(speed_bound/1.0))
        for j in range(steps+1):
            t=j/steps
            p=p0*(1-t)**3+p1*(3*(1-t)**2*t)+p2*(3*(1-t)*t*t)+p3*t**3
            distance=bvh.find_nearest(p)[3]
            if distance is None:raise RuntimeError('Safety BVH nearest query failed')
            distance=min(distance,100.)
            certified=distance-speed_bound/(2*steps)
            segment_min=min(segment_min,certified)
            if certified<lower:
                lower=certified
                closest_frame=i+1+t
                closest_position=tuple(round(v,3) for v in p)
            checks+=1
        segment_bounds.append(segment_min)
    scene=bpy.context.scene
    angular=[]
    previous=None
    for tick in range((count-1)*4+1):
        frame=1+tick/4
        scene.frame_set(int(frame),subframe=frame-int(frame))
        q=np.array(camera.rotation_quaternion,dtype=float)
        q/=np.linalg.norm(q)
        if previous is not None:
            if np.dot(previous,q)<0:
                q=-q
            # atan2 avoids single-precision acos quantization at low angular speeds.
            angle=4*atan2(float(np.linalg.norm(previous-q)),float(np.linalg.norm(previous+q)))
            angular.append(angle*180/pi*fps*4)
        previous=q.copy()
    report=dict(frames=count,smoothing_sigma_frames=12,
        min_building_distance_lower_bound_m=round(lower,3),distance_checks=checks,
        max_angular_velocity_deg_s=round(max(angular),3),
        peak_angular_velocity_frame=round(1+(angular.index(max(angular))+1)/4,2),
        max_rotation_per_quarter_frame_deg=round(max(angular)/(fps*4),4),
        max_angular_speed_change_per_quarter_frame_deg_s=round(float(np.abs(np.diff(angular)).max()),3),
        max_linear_speed_m_s=round(float(np.linalg.norm(velocity,axis=1).max()*fps),3),
        max_linear_acceleration_m_s2=round(float(np.linalg.norm(second,axis=1).max()*fps**2),3),
        position_acceleration_continuous=True,collision_pushes=0,
        zero_collisions=lower>=clearance,clearance_required_m=clearance)
    report.update(closest_frame=round(closest_frame,3),closest_position=closest_position)
    if audit_windows:
        report["windows"]={name:dict(first_frame=start,last_frame=end,
            min_distance_lower_bound_m=round(min(segment_bounds[start-1:end-1]),3))
            for name,start,end in audit_windows}
    print("[CINEMATIC HEALTH]",report,flush=True)
    if lower<clearance:
        raise RuntimeError(f"Cinematic curve clearance {lower:.3f} m is below {clearance} m")
    return report
