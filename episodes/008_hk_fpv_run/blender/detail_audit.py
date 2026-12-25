"""Read-only checks for the frozen opening and the actual loaded survey assets."""
from pathlib import Path
import json
import numpy as np
import bpy
from mathutils import Vector


def audit_opening(camera):
    folder=Path(__file__).parent
    locked=json.loads((folder/'cwb_camera_locked.json').read_text())
    errors=[]
    for owner,label in [(camera,'camera'),(camera.data,'lens')]:
        for original in locked[label]:
            baseline=bpy.data.actions.new('Temporary frozen opening audit')
            reference=baseline.fcurves.new(original['path'],index=original['index'])
            reference.keyframe_points.add(len(original['keys']))
            for key,saved in zip(reference.keyframe_points,original['keys']):
                key.interpolation=saved['interpolation']
                key.handle_left_type=key.handle_right_type='FREE'
                key.co=saved['co'];key.handle_left=saved['left'];key.handle_right=saved['right']
            current=next(c for c in owner.animation_data.action.fcurves
                         if c.data_path==original['path'] and c.array_index==original['index'])
            errors.extend(abs(current.evaluate(t)-reference.evaluate(t)) for t in np.arange(1,195.001,.125))
            bpy.data.actions.remove(baseline)
    report=dict(frames=[1,195],max_fcurve_difference=float(max(errors)),checks=len(errors),
                includes=['location','quaternion','lens','subframes'])
    print('[LOCKED CWB CURVE AUDIT]',report,flush=True)
    assert report['max_fcurve_difference']<1e-5,report
    return report


def audit_tiles(scene,objects,camera,positions):
    records=[]
    for ob in objects:
        if ob.type!='MESH' or not ob.get('survey_tile'):continue
        corners=[ob.matrix_world@Vector(q) for q in ob.bound_box]
        lo=np.min(corners,axis=0);hi=np.max(corners,axis=0)
        distance=float(np.min(np.linalg.norm(np.maximum(np.maximum(lo[:2]-positions[:,:2],positions[:,:2]-hi[:2]),0),axis=1)))
        candidate=False
        for f in range(1,196,5):
            scene.frame_set(f);matrix=camera.matrix_world.inverted()
            local=[matrix@q for q in corners]
            scale=36/camera.data.lens
            if any(q.z<0 and abs(q.x)<-q.z*scale and abs(q.y)<-q.z*scale*.5625 for q in local):
                candidate=True;break
        if not candidate and distance>500:continue
        photos={n.image for mat in ob.data.materials if mat and mat.use_nodes
                for n in mat.node_tree.nodes if n.type=='TEX_IMAGE' and n.image}
        tile=ob['survey_tile']
        full=Path(__file__).resolve().parents[3]/'assets/3d/hongkong/official/full_detail'/(tile+'.blend')
        record=dict(tile=tile,faces=len(ob.data.polygons),route_distance_xy_m=round(distance,2),
                    act1_frustum_candidate=candidate,full_obj_restored=full.exists(),
                    modifiers=[m.type for m in ob.modifiers],
                    images=[dict(name=im.name,size=list(im.size),color_space=im.colorspace_settings.name,
                                 sharp_cache='textures_sharp' in im.filepath) for im in photos])
        records.append(record)
        print('[LOADED TILE DETAIL]',json.dumps(record),flush=True)
    return dict(tiles=records,all_city_faces=sum(len(o.data.polygons) for o in objects if o.type=='MESH'),
                policy='No decimation or texture resizing within 500m XY of the complete sampled flight path. Existing context GLBs retain their native LOD; procedural detail does not restore missing photographed geometry.')
