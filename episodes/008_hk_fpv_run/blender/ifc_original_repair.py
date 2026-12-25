"""Keep the measured IFC, its UVs and its base. Trim only tile-overlap surfaces."""
from pathlib import Path
import json,math
import bpy,bmesh,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SEAM_Y=816250.-816113.  # shared boundary from the official tile catalog, not a guessed tower shape
BASE_PROTECT_Z=54.

def clip_polygon(poly,axis,value,keep_lower):
    result=[]
    if not poly:return result
    for a,b in zip(poly,poly[1:]+poly[:1]):
        da=a[0][axis]-value;db=b[0][axis]-value
        inside_a=da<=1e-7 if keep_lower else da>=-1e-7
        inside_b=db<=1e-7 if keep_lower else db>=-1e-7
        if inside_a:result.append(a)
        if inside_a!=inside_b:
            t=da/(da-db)
            result.append((a[0].lerp(b[0],t),a[1].lerp(b[1],t)))
    compact=[]
    for point in result:
        if not compact or (point[0]-compact[-1][0]).length>1e-7:compact.append(point)
    if len(compact)>1 and (compact[0][0]-compact[-1][0]).length<1e-7:compact.pop()
    return compact

def local_base_probes(ob):
    mesh=ob.data;coords=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',coords)
    matrix=np.array(ob.matrix_world);coords=coords.reshape(-1,3)@matrix[:3,:3].T+matrix[:3,3]
    faces=np.array([p.vertices[:] for p in mesh.polygons],dtype=np.int32)
    centers=coords[faces].mean(axis=1)
    selected=(np.linalg.norm(centers[:,:2]-[127.5,155],axis=1)<65)
    indices,reverse=np.unique(faces[selected].ravel(),return_inverse=True)
    tree=BVHTree.FromPolygons([Vector(v) for v in coords[indices]],reverse.reshape(-1,3).tolist(),all_triangles=True)
    heights=[]
    for x in [95,110,125,140,155]:
        for y in [120,137,155,175,190]:
            hit=tree.ray_cast(Vector((x,y,53.9)),Vector((0,0,-1)),100)[0]
            heights.append(None if hit is None else float(hit.z))
    return heights

def repair_original_ifc_seam(city):
    records=[]
    for ob in city:
        tile=ob.get('survey_tile')
        if tile not in {'tile_20_28','tile_20_29'}:continue
        before=local_base_probes(ob);mesh=ob.data;matrix=ob.matrix_world;inverse=matrix.inverted()
        coordinates=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',coordinates)
        transform=np.array(matrix);coordinates=coordinates.reshape(-1,3)@transform[:3,:3].T+transform[:3,3]
        faces=np.array([p.vertices[:] for p in mesh.polygons],dtype=np.int32);center=coordinates[faces].mean(axis=1)
        south=tile=='tile_20_28'
        wrong=(coordinates[faces][:,:,1].max(axis=1)>SEAM_Y+1e-6) if south else (coordinates[faces][:,:,1].min(axis=1)<SEAM_Y-1e-6)
        eligible=np.flatnonzero(wrong&(center[:,0]>85)&(center[:,0]<175)&(center[:,1]>115)&(center[:,1]<205)&(coordinates[faces][:,:,2].max(axis=1)>BASE_PROTECT_Z))
        bm=bmesh.new();bm.from_mesh(mesh);bm.faces.ensure_lookup_table()
        uv=bm.loops.layers.uv.active
        added=0;changed=0;crossing_base=0;cache={}
        originals=[bm.faces[int(i)] for i in eligible]
        for face in originals:
            poly=[(matrix@loop.vert.co,loop[uv].uv.copy()) for loop in face.loops]
            low=clip_polygon(poly,2,BASE_PROTECT_Z,True)
            high=clip_polygon(poly,2,BASE_PROTECT_Z,False)
            owned=clip_polygon(high,1,SEAM_Y,south)
            if len(high)<3:continue
            # Preserve the complete lower polygon, including triangles crossing z54.
            # The former code deleted those triangles as a whole; this one splits them.
            if len(low)>=3:crossing_base+=1
            for loop,(point,_) in zip(face.loops,poly):cache.setdefault(tuple(round(v,6) for v in point),loop.vert)
            mat=face.material_index;smooth=face.smooth
            bm.faces.remove(face);changed+=1
            for polygon in [low,owned]:
                if len(polygon)<3:continue
                for i in range(1,len(polygon)-1):
                    triangle=[polygon[0],polygon[i],polygon[i+1]]
                    if (triangle[1][0]-triangle[0][0]).cross(triangle[2][0]-triangle[0][0]).length<1e-9:continue
                    verts=[]
                    for point,texcoord in triangle:
                        key=tuple(round(v,6) for v in point)
                        if key not in cache:cache[key]=bm.verts.new(inverse@point)
                        verts.append(cache[key])
                    if len(set(verts))<3:continue
                    new=bm.faces.new(verts);new.material_index=mat;new.smooth=smooth
                    for loop,(_,texcoord) in zip(new.loops,triangle):loop[uv].uv=texcoord
                    added+=1
        bm.normal_update();bm.to_mesh(mesh);bm.free();mesh.update()
        after=local_base_probes(ob);differences=[]
        for a,b in zip(before,after):
            assert (a is None)==(b is None),f'Original IFC base coverage changed: {tile}'
            if a is not None:differences.append(abs(a-b))
        error=max(differences,default=0.)
        assert error<.002,f'Original IFC base moved: {tile}, {error}'
        record=dict(tile=tile,upper_seam_faces_split_or_trimmed=changed,retained_triangles=added,
                    crossing_base_triangles_preserved=crossing_base,base_probe_max_difference_m=error,
                    original_base_hits=sum(v is not None for v in before))
        records.append(record);print('[ORIGINAL IFC SEAM]',record,flush=True)
    assert len(records)==2,'Both official IFC sheets must be loaded'
    assert not any(o.get('survey_tile') in {'HERO_TWO_IFC','Two_IFC_unified_shell'} for o in city)
    report=dict(mode='original_official_survey',seam_y_world_m=SEAM_Y,base_protected_below_z_m=BASE_PROTECT_Z,
                policy='Keep original coordinates, photographs, UVs, crown and base. Assign only the overlapping upper facade to each official tile boundary; split triangles rather than deleting their lower portions.',
                generated_tower_or_podium_objects=0,source_assets_modified=False,tiles=records)
    (Path(__file__).resolve().parents[1]/'reports/ifc_original_restoration.json').write_text(json.dumps(report,indent=2)+'\n')
    return report
