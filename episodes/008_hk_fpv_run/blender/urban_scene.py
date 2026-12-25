"""28-second inland city-canyon FPV with persistent crown and coastline framing."""
from pathlib import Path
import json
import math
import numpy as np
import bpy
from mathutils import Vector,Quaternion
from hk_world import clean_photogrammetry_spikes,complete_boc_masts,harbour,load_hongkong_city
from urban_flight import FLIGHT_CONFIG as FLIGHT,build_motion,smooth,heading_transition
from framing_audit import audit_waterfront
from detail_audit import audit_opening,audit_tiles
from hk_world import prepare_single_original_ifc
from studio.blender_cg.fpv_drone_rig import spline,gaussian_smooth,bake_cinematic_camera,audit_cinematic_track


def view_rotation(yaw,pitch,bank=0.):
    direction=Vector((math.cos(yaw)*math.cos(pitch),math.sin(yaw)*math.cos(pitch),math.sin(pitch)))
    return direction.to_track_quat('-Z','Y') @ Quaternion((0,0,1),-bank)


def make_flight_camera(scene):
    points,meta=build_motion()
    velocity=np.gradient(points,axis=0);acceleration=np.gradient(velocity,axis=0)
    horizontal=np.maximum(np.linalg.norm(velocity[:,:2],axis=1),.001)
    curvature=(velocity[:,0]*acceleration[:,1]-velocity[:,1]*acceleration[:,0])/horizontal**3
    bank=-math.radians(34)*np.tanh(curvature*120)
    bank=gaussian_smooth(bank[:,None],4).ravel();bank[0]=0
    heading=np.unwrap(np.arctan2(velocity[:,1],velocity[:,0]))
    heading=gaussian_smooth(heading[:,None],3).ravel()
    recovery_start=math.atan2(155-points[399,1],130-points[399,0])
    recovery_end=heading[440]
    start_back=math.degrees(heading[594])%360
    if start_back<120:start_back+=360
    rotations=[];lenses=[]
    for i,p in enumerate(points):
        f=i+1;yaw=heading[i]
        pitch=np.clip(math.atan2(velocity[i,2],horizontal[i]),math.radians(-12),math.radians(8))-math.radians(2)
        q=view_rotation(yaw,pitch,bank[i]);lens=12.5
        if 210<=f<=310:
            delta=Vector((130,155,421))-Vector(p)
            target=view_rotation(math.atan2(delta.y,delta.x),min(math.radians(70),math.atan2(delta.z,math.hypot(delta.x,delta.y))))
            q=q.slerp(target,float(smooth((f-210)/30)));lens=13.5
        if 310<f<=355:
            target_z=421-400*float(smooth((f-335)/20))
            delta=Vector((130,155,target_z))-Vector(p)
            roll=math.radians(180)*float(smooth((f-310)/25))*(1-float(smooth((f-335)/40)))
            q=view_rotation(math.atan2(delta.y,delta.x),math.atan2(delta.z,math.hypot(delta.x,delta.y)),roll);lens=13.5
        elif 355<f<440:
            look_yaw=math.atan2(155-p[1],130-p[0])
            if f<=400:
                roll=math.radians(180)*(1-float(smooth((f-335)/40)))
                q=view_rotation(look_yaw,math.radians(-75),roll)
            else:
                u=float(smooth((f-400)/40))
                q=view_rotation(float(heading_transition(recovery_start,recovery_end,(f-400)/40)),math.radians(-75+73*u),bank[i]*u)
            lens=13.5
        if 595<=f<695:
            endpoint=math.degrees(math.atan2(30-points[694,1],-3100-points[694,0]))%360
            yaw=math.radians(spline([(595,start_back),(620,285.),(645,350.),(670,345.),(695,endpoint)],f))
            roll=math.radians(32)*float(smooth((f-625)/25))
            q=view_rotation(yaw,math.radians(-5),roll);lens=12.
        elif f>=695:
            delta=Vector((-3050,0,100))-Vector(p)
            roll=math.radians(32)*(1-float(smooth((f-730)/45)))
            q=view_rotation(math.atan2(delta.y,delta.x),math.atan2(delta.z,math.hypot(delta.x,delta.y)),roll)
            q=q.slerp(Vector((1.,-.2,-.07)).to_track_quat('-Z','Y'),float(smooth((f-730)/60)));lens=12.
        if 565<=f<=695:
            # The elevated turn must look across the coastal towers, rather
            # than following the old south-facing yaw into Mount Davis.
            coastal=Vector((-2900.,220.,150.))-Vector(p)
            coast_q=view_rotation(math.atan2(coastal.y,coastal.x),math.atan2(coastal.z,math.hypot(coastal.x,coastal.y)),bank[i])
            weight=float(smooth((f-565)/30)*(1-smooth((f-675)/20)))
            q=q.slerp(coast_q,weight);lens=12.
        if 197<=f<=450:
            target=Vector((130,155,min(421,p[2]+25)))
            delta=target-Vector(p)
            spiral_q=view_rotation(math.atan2(delta.y,delta.x),math.atan2(delta.z,math.hypot(delta.x,delta.y)),math.radians(-30))
            if f<230:q=q.slerp(spiral_q,float(smooth((f-196)/34)))
            elif f<=355:q=spiral_q
            else:
                look=Vector((130,155,p[2]-100))-Vector(p)
                q=view_rotation(math.atan2(look.y,look.x),math.atan2(look.z,math.hypot(look.x,look.y)),math.radians(-30)*(1-float(smooth((f-355)/50))))
                q=q.slerp(view_rotation(heading[450],math.radians(-4),bank[i]),float(smooth((f-390)/60)))
            lens=13.5
        rotations.append(tuple(q));lenses.append(lens)
    camera=bpy.data.objects.new('FPV | 840-frame urban canyons',bpy.data.cameras.new('City canyon wide'))
    scene.collection.objects.link(camera);scene.camera=camera
    camera.data.clip_start,camera.data.clip_end=.5,25000.
    lenses=gaussian_smooth(np.array(lenses)[:,None],5).ravel()
    points,derivative,second=bake_cinematic_camera(camera,points,rotations,lenses,sigma=FLIGHT['rotation_sigma'],prefiltered_positions=True)
    locked=json.loads(Path(__file__).with_name('cwb_camera_locked.json').read_text(encoding='utf-8'))
    motion=np.load(Path(__file__).with_name('spiral_motion.npz'));delta=points-motion['positions'];derivative=motion['velocity']+np.gradient(delta,axis=0);second=motion['second']+np.gradient(np.gradient(delta,axis=0),axis=0)
    for c in camera.animation_data.action.fcurves:
        if c.data_path=='location':
            for i,k in enumerate(c.keyframe_points):
                k.handle_left_type=k.handle_right_type='FREE'
                k.handle_left=(i+1-1/3,k.co.y-derivative[i,c.array_index]/3)
                k.handle_right=(i+1+1/3,k.co.y+derivative[i,c.array_index]/3)
    for owner,label in [(camera,'camera'),(camera.data,'lens')]:
        for c in owner.animation_data.action.fcurves:
            original=next(v for v in locked[label] if v['path']==c.data_path and v['index']==c.array_index)
            for k,old in zip(c.keyframe_points[:196],original['keys'][:196]):
                k.interpolation=old['interpolation'];k.handle_left_type=k.handle_right_type='FREE'
                k.co=old['co'];k.handle_left=old['left'];k.handle_right=old['right']
    frozen=json.loads(Path(__file__).with_name('camera_pre_kowloon.json').read_text())
    for owner,old_curves in zip([camera,camera.data],frozen):
        for curve in owner.animation_data.action.fcurves:
            old=next(c for c in old_curves if c['path']==curve.data_path and c['index']==curve.array_index)
            for key,saved in zip(curve.keyframe_points[:560],old['keys'][:560]):
                key.interpolation=saved['interpolation'];key.handle_left_type=key.handle_right_type='FREE'
                key.co=saved['co'];key.handle_left=saved['left'];key.handle_right=saved['right']
    print('[LOCKED CAMERA] f001-f560 copied exactly including quaternion, lens and Bezier handles',flush=True)
    print('[FROZEN OPENING] f001-f195 restored including location, quaternion, lens and handles',flush=True)
    print('[SPEED CONTINUITY]',float(np.linalg.norm(derivative[:740],axis=1).min()*30),float(np.linalg.norm(derivative[:740],axis=1).max()*30),flush=True)
    print('[FIXED TIMELINE]',meta,flush=True)
    return camera,points,derivative,second,meta


def audit_inland(points):
    mask=bpy.data.images.get('harbour_land_mask.png')
    pixels=np.empty(len(mask.pixels),np.float32);mask.pixels.foreach_get(pixels)
    land=pixels.reshape(mask.size[1],mask.size[0],4)[:,:,0]
    failed=[];heights=[]
    for start,end in ((1,195),(451,560)):
        for f in range(start,end+1):
            p=points[f-1]
            ix=int(np.clip((p[0]+4800)/2,0,mask.size[0]-1));iy=int(np.clip((p[1]+1400)/2,0,mask.size[1]-1))
            if land[iy,ix]<.5:failed.append(f)
            heights.append(float(p[2]))
    report=dict(frames_checked=len(heights),offshore_frames=failed,min_z_m=min(heights),max_z_m=max(heights))
    print('[URBAN LAND AUDIT]',report,flush=True)
    if failed:raise RuntimeError(f'Urban flight left the island at {failed}')
    return report


def build_scene(config):
    if config['frame_count']!=840 or config['fps']!=30:raise ValueError('This shot is locked to 840 frames at 30 fps')
    bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene
    scene.render.fps=30;scene.render.fps_base=1.
    scene.frame_start,scene.frame_end,scene.frame_step=1,840,1
    city,_=load_hongkong_city()
    clean_photogrammetry_spikes(city);prepare_single_original_ifc(city);city+=complete_boc_masts(city)
    from seal_polish import polish,cleanup_crown_float
    polish(city)
    bpy.context.view_layer.update()
    camera,points,derivative,second,meta=make_flight_camera(scene)
    cleanup_crown_float(city,camera)
    opening=audit_opening(camera)
    details=audit_tiles(scene,city,camera,points)
    reports=Path(__file__).resolve().parents[1]/'reports'
    (reports/'cwb_asset_audit_upgraded.json').write_text(json.dumps(dict(opening=opening,**details),indent=2)+'\n',encoding='utf-8')
    health=audit_cinematic_track(camera,city,points,derivative,second,clearance=22.,audit_windows=[(name,*interval) for name,interval in meta['phases'].items()]+[('revised_west',565,675)])
    assert health['windows']['revised_west']['min_distance_lower_bound_m']>=25.,'Revised west segment must maintain25m clearance'
    inland=audit_inland(points)
    return_view=audit_waterfront(scene,camera,646,840,min_sea=1)
    scene.frame_set(840);direction=camera.rotation_quaternion @ Vector((0,0,-1))
    assert direction.x>.8 and direction.y<-.05
    health.update(timing=meta,inland=inland,shutter=.15,collision_pushes=0,smoothing_sigma_frames=FLIGHT['rotation_sigma'],final_camera_forward=list(direction),max_height_m=float(points[:,2].max()),route_policy='Offline control points checked against the original city; fixed cinematic timing')
    reports=Path(__file__).resolve().parents[1]/'reports'
    for name,data in [('urban_28_health',health),('urban_28_return_visibility',return_view)]:
        (reports/(name+'.json')).write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    print('[28 SECOND SAFETY]',health,flush=True)
    harbour(scene,840)
    scene.render.fps=30;scene.render.fps_base=1.
    scene.frame_start,scene.frame_end,scene.frame_step=1,840,1
    scene.render.use_motion_blur=True;scene.render.motion_blur_shutter=.15
    scene.render.motion_blur_position='CENTER';scene.render.use_persistent_data=True
    scene.frame_set(1)
