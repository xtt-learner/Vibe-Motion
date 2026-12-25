"""Frame-by-frame visibility checks against measured city roofs and the harbour datum."""
import json
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector
from studio.blender_cg.paths import resolve_asset_path


def audit_waterfront(scene,camera,start=446,end=600,min_buildings=3,min_sea=3):
    graph=bpy.context.evaluated_depsgraph_get()
    rows=json.loads(resolve_asset_path("3d/hongkong/official/corridor_index.json").read_text("utf-8"))
    a=np.array([[(float(r["MIN_LNG"])+float(r["MAX_LNG"]))/2-114.15,
                 (float(r["MIN_LAT"])+float(r["MAX_LAT"]))/2-22.28,1.] for r in rows])
    b=np.array([[(float(r["MIN_X"])+float(r["MAX_X"]))/2-834328,
                 (float(r["MIN_Y"])+float(r["MAX_Y"]))/2-816113] for r in rows])
    transform=np.linalg.lstsq(a,b,rcond=None)[0]
    osm=json.loads(resolve_asset_path("3d/hongkong/osm_hk_corridor.json").read_text("utf-8"))
    roofs=[]
    for item in osm["elements"]:
        if not item.get("tags",{}).get("building") or not item.get("geometry"):
            continue
        outline=np.array([[p["lon"]-114.15,p["lat"]-22.28,1.] for p in item["geometry"]]) @ transform
        x,y=outline.mean(axis=0)
        if not (-3700<x<300 and -350<y<1000):
            continue
        hit,point,_,_,ob,_=scene.ray_cast(graph,Vector((x,y,900)),Vector((0,0,-1)),distance=1000)
        if hit and point.z>32:
            roofs.append(tuple(point+Vector((0,0,.7))))
    probes=np.array(roofs)
    mask=bpy.data.images.get("harbour_land_mask.png")
    values=np.empty(len(mask.pixels),np.float32)
    mask.pixels.foreach_get(values)
    alpha=values.reshape(mask.size[1],mask.size[0],4)[:,:,0].copy()
    aprons={"tile_7_28","tile_8_29"}|{f"tile_{x}_31" for x in range(10,19)}

    def first_visible(origin,direction,max_distance=20000):
        p=origin.copy()
        for _ in range(14):
            hit,point,_,_,ob,_=scene.ray_cast(graph,p,direction,distance=max_distance)
            if not hit:
                return None
            tile=ob.get("survey_tile","")
            if tile.startswith("tile_") and not tile.startswith("tile_+"):
                ix=min(alpha.shape[1]-1,max(0,int((point.x+4800)/2)))
                iy=min(alpha.shape[0]-1,max(0,int((point.y+1400)/2)))
                ceiling=90 if tile in aprons else 38
                if alpha[iy,ix]<.5 and point.z<ceiling:
                    p=point+direction*.03
                    continue
            return point
        return None

    records=[]
    for frame in range(start,end+1):
        scene.frame_set(frame)
        rotation=camera.rotation_quaternion.to_matrix()
        local=(probes-np.array(camera.location)) @ np.array(rotation)
        depth=-local[:,2]
        scale=36/camera.data.lens
        u=.5+local[:,0]/np.maximum(.001,depth)/scale
        v=.5+local[:,1]/np.maximum(.001,depth)/(scale*9/16)
        candidates=np.flatnonzero((depth>0)&(u>.025)&(u<.975)&(v>.025)&(v<.975))
        visible=0
        for index in candidates[np.argsort(depth[candidates])]:
            delta=Vector(probes[index])-camera.location
            point=first_visible(camera.location,delta.normalized(),delta.length+4)
            if point is not None and (point-camera.location).length>delta.length-35:
                visible+=1
            if visible>=8:
                break
        sea=0
        for col in range(12):
            for row in range(6):
                local_ray=Vector((((col+.5)/12-.5)*scale,((row+.5)/6-.5)*scale*9/16,-1))
                direction=(rotation @ local_ray).normalized()
                if direction.z>=0:
                    continue
                water_distance=(1.4-camera.location.z)/direction.z
                point=first_visible(camera.location,direction,water_distance+2)
                if point is None or (point-camera.location).length>=water_distance-.5:
                    sea+=1
        records.append(dict(frame=frame,visible_building_probes=visible,sea_rays=sea))
    failed=[r for r in records if r["visible_building_probes"]<min_buildings or r["sea_rays"]<min_sea]
    result=dict(first_frame=start,last_frame=end,frames_checked=len(records),
                min_visible_building_probes=min(r["visible_building_probes"] for r in records),
                min_sea_rays=min(r["sea_rays"] for r in records),failed_frames=failed,frames=records)
    print("[WATERFRONT VISIBILITY]",{k:v for k,v in result.items() if k!="frames"},flush=True)
    if failed:
        raise RuntimeError(f"Waterfront framing fails at {[r['frame'] for r in failed]}")
    return result
