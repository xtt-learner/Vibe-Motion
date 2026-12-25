"""Official IFC exterior, seamless podium connection and protected Z12 streets."""
from pathlib import Path
import json,math
import bpy,bmesh,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from ifc_original_repair import clip_polygon

FLOOR=12.
FOUNDATION_BOTTOM=-10.
PODIUM_TOP=38.

def world_arrays(ob):
    mesh=ob.data;c=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',c)
    m=np.array(ob.matrix_world);c=c.reshape(-1,3)@m[:3,:3].T+m[:3,3]
    f=np.array([p.vertices[:] for p in mesh.polygons],np.int32)
    return c,f

def plane_clip(poly,normal,offset,inside=True):
    result=[]
    if not poly:return result
    for a,b in zip(poly,poly[1:]+poly[:1]):
        da=normal.dot(a[0])-offset;db=normal.dot(b[0])-offset
        ia=da<=1e-7 if inside else da>=-1e-7
        ib=db<=1e-7 if inside else db>=-1e-7
        if ia:result.append(a)
        if ia!=ib:
            t=da/(da-db);result.append((a[0].lerp(b[0],t),a[1].lerp(b[1],t)))
    compact=[]
    for p in result:
        if not compact or (p[0]-compact[-1][0]).length>1e-7:compact.append(p)
    if len(compact)>1 and (compact[-1][0]-compact[0][0]).length<1e-7:compact.pop()
    return compact

def cylinder_planes(center,radius):
    # Inscribed polygon: no removed point lies outside the specified cylinder.
    for angle in np.linspace(0,math.tau,48,endpoint=False):
        normal=Vector((math.cos(angle),math.sin(angle),0))
        yield normal,normal.dot(Vector((*center,0)))+radius*math.cos(math.pi/48)

def triangulate(poly):
    for i in range(1,len(poly)-1):
        tri=[poly[0],poly[i],poly[i+1]]
        if (tri[1][0]-tri[0][0]).cross(tri[2][0]-tri[0][0]).length>1e-8:yield tri


def measured_wall_envelope(triangles):
    """Stitch the measured convex wall outline; never synthesize a tower profile.

    The survey contains folded, intersecting sheets even within one tile. Exact
    self-union cannot close these open sheets. Cross-sections retain the official
    extreme points while discarding the interior folds. Crown and podium stay raw.
    """
    body=[];untouched=[]
    for item in triangles:
        height=sum(p.z for p,_ in item[0])/3
        if 65<height<385:body.append(item)
        elif height>=385:untouched.append(item)
    coords=np.array([[tuple(p) for p,_ in tri] for tri,_,_ in body])
    low=coords[:,:,2].min(1);high=coords[:,:,2].max(1)

    def outline(z):
        faces=coords[(low<=z+1e-5)&(high>=z-1e-5)];points=[]
        for a,b in [(0,1),(1,2),(2,0)]:
            pa,pb=faces[:,a],faces[:,b];dz=pb[:,2]-pa[:,2]
            crossing=(np.abs(dz)>1e-8)&((pa[:,2]-z)*(pb[:,2]-z)<=1e-7)
            t=(z-pa[crossing,2])/dz[crossing]
            points.extend((pa[crossing,:2]+t[:,None]*(pb[crossing,:2]-pa[crossing,:2])).tolist())
            points.extend(pa[np.abs(pa[:,2]-z)<1e-5,:2].tolist())
        points=sorted(set(tuple(round(v,6) for v in p) for p in points))
        def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        lower=[];upper=[]
        for p in points:
            while len(lower)>1 and cross(lower[-2],lower[-1],p)<=1e-6:lower.pop()
            lower.append(p)
        for p in reversed(points):
            while len(upper)>1 and cross(upper[-2],upper[-1],p)<=1e-6:upper.pop()
            upper.append(p)
        return [(x,y,z) for x,y in lower[:-1]+upper[:-1]]

    levels=sorted(set([65.,385.]+list(np.arange(66.,385.,2.))))
    rings=[outline(z) for z in levels];wall=[]
    assert all(len(ring)>=3 for ring in rings),'Official wall section is missing'
    # Shared columns avoid T junctions and internal caps between adjacent sections.
    origin=np.array([127.94384765625,154.92800903320312])
    angles=set(np.arange(0.,360.,1.).tolist())
    for ring in rings:
        angles.update(round((math.degrees(math.atan2(y-origin[1],x-origin[0]))%360)*4)/4%360 for x,y,_ in ring)
    angles=np.radians(sorted(angles));directions=np.c_[np.cos(angles),np.sin(angles)]
    sampled=[];outline_error=0.
    for ring in rings:
        points=np.array(ring)[:,:2];edge=np.roll(points,-1,axis=0)-points
        normals=np.c_[edge[:,1],-edge[:,0]];offset=np.einsum('ij,ij->i',normals,points-origin)
        denominator=normals@directions.T
        distance=np.min(np.divide(offset[:,None],denominator,out=np.full_like(denominator,np.inf),where=denominator>1e-8),axis=0)
        xy=origin+distance[:,None]*directions
        sampled.append([Vector((x,y,ring[0][2])) for x,y in xy])
        seg=np.roll(xy,-1,axis=0)-xy
        for point in points:
            t=np.clip(np.sum((point-xy)*seg,axis=1)/np.sum(seg*seg,axis=1),0,1)
            outline_error=max(outline_error,float(np.min(np.linalg.norm(xy+t[:,None]*seg-point,axis=1))))
    base_outline=rings[0]
    lower=[ [Vector((p.x,p.y,z)) for p in sampled[0]] for z in [FOUNDATION_BOTTOM,FLOOR,PODIUM_TOP] ]
    sampled=lower+sampled
    for bottom,top in zip(sampled,sampled[1:]):
        for j in range(len(angles)):
            k=(j+1)%len(angles)
            for vertices in [(bottom[j],bottom[k],top[k]),(bottom[j],top[k],top[j])]:
                wall.append(([(v,Vector((0.,0.))) for v in vertices],0,True))
    bottom=sampled[0];middle=Vector((*origin,FOUNDATION_BOTTOM))
    for j in range(len(bottom)):
        wall.append(([(v,Vector((0.,0.))) for v in (middle,bottom[(j+1)%len(bottom)],bottom[j])],0,False))
    print('[OFFICIAL OUTLINE CHECK]',len(angles),outline_error,flush=True)
    assert outline_error<.15,f'The repaired skin departed from the official measured outline: {outline_error}m'
    return untouched+wall,dict(method='Original measured cross-section exterior stitching; no circular or square replacement',
        section_spacing_m=2.,section_count=len(rings),source_wall_triangles=len(body),stitched_wall_triangles=len(wall),
        max_section_outline_error_m=outline_error,shared_wall_columns=len(angles),
        protected_original_crown_z_min_m=385.,base_outline_xy=[list(p[:2]) for p in base_outline],
        facade_bottom_m=FOUNDATION_BOTTOM,podium_top_m=PODIUM_TOP)


def footprint_planes(outline,center,scale):
    points=[Vector((center[0]+(x-center[0])*scale,center[1]+(y-center[1])*scale,0)) for x,y in outline]
    for a,b in zip(points,points[1:]+points[:1]):
        edge=b-a;normal=Vector((edge.y,-edge.x,0)).normalized()
        yield normal,normal.dot(a)


def preserved_podium(sources,center,radius,outline,materials):
    """Retain the accepted real mall outside the cleared tower footprint."""
    bm=bmesh.new();layer=bm.loops.layers.uv.new('Original podium UV');cache={};seen=set();offset=0
    for ob in sources:
        c,f=world_arrays(ob);mean=c[f].mean(1);z=c[f][:,:,2]
        candidates=np.flatnonzero((np.linalg.norm(mean[:,:2]-center,axis=1)<radius+8)&(z.min(1)<40)&(z.max(1)>FLOOR))
        uv=ob.data.uv_layers.active
        for index in candidates:
            face=ob.data.polygons[int(index)]
            poly=[(Vector(c[v]),uv.data[l].uv.copy()) for v,l in zip(face.vertices,face.loop_indices)]
            poly=clip_polygon(clip_polygon(poly,2,FLOOR,False),2,40.,True)
            poly=clip_polygon(poly,1,137.,ob['survey_tile']=='tile_20_28')
            for normal,d in cylinder_planes(center,radius):poly=plane_clip(poly,normal,d)
            outside=[];inside=poly
            for normal,d in footprint_planes(outline,center,1.01):
                outside.append(plane_clip(inside,normal,d,False));inside=plane_clip(inside,normal,d,True)
                if len(inside)<3:break
            for part in outside:
                for tri in triangulate(part):
                    keys=[tuple(round(v,5) for v in p) for p,_ in tri];signature=tuple(sorted(keys))
                    if len(set(keys))<3 or signature in seen:continue
                    seen.add(signature);verts=[]
                    for key,(point,_) in zip(keys,tri):
                        if key not in cache:cache[key]=bm.verts.new(point)
                        verts.append(cache[key])
                    new=bm.faces.new(verts);new.material_index=offset+face.material_index;new.smooth=face.use_smooth
                    for loop,(_,texcoord) in zip(new.loops,tri):loop[layer].uv=texcoord
        offset+=len(ob.data.materials)
    bm.normal_update();mesh=bpy.data.meshes.new('Official IFC Mall | retained podium');bm.to_mesh(mesh);bm.free()
    for mat in materials:mesh.materials.append(mat)
    podium=bpy.data.objects.new('IFC Mall | preserved original podium',mesh);bpy.context.collection.objects.link(podium)
    podium['survey_tile']='IFC_ORIGINAL_PODIUM'
    return podium


def solid_foundation(center,outline,material):
    # Slight overlap with the retained original podium prevents a hairline gap.
    points=[(center[0]+(x-center[0])*1.025,center[1]+(y-center[1])*1.025) for x,y in outline]
    n=len(points);vertices=[(x,y,z) for z in [FOUNDATION_BOTTOM,PODIUM_TOP] for x,y in points]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]
    mesh=bpy.data.meshes.new('IFC core foundation | closed solid');mesh.from_pydata(vertices,[],faces);mesh.update()
    bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
    mesh.materials.append(material)
    base=bpy.data.objects.new('IFC Mall | buried solid core',mesh);bpy.context.collection.objects.link(base)
    base['survey_tile']='IFC_BASE_SOLID'
    bm=bmesh.new();bm.from_mesh(mesh);assert all(e.is_manifold for e in bm.edges),'Foundation is not closed';bm.free()
    return base

def base_probes(city,center):
    vertices=[];triangles=[]
    for ob in city:
        if ob.type!='MESH':continue
        c,f=world_arrays(ob);m=c[f].mean(axis=1)
        near=(np.linalg.norm(m[:,:2]-center,axis=1)<75)&(c[f][:,:,2].min(axis=1)<FLOOR)
        if not near.any():continue
        ids,reverse=np.unique(f[near].ravel(),return_inverse=True);base=len(vertices)
        vertices.extend(Vector(p) for p in c[ids]);triangles.extend((reverse.reshape(-1,3)+base).tolist())
    tree=BVHTree.FromPolygons(vertices,triangles,all_triangles=True);result=[]
    for x in [95,110,125,140,155,170]:
        for y in [115,130,145,160,175,190]:
            hit=tree.ray_cast(Vector((x,y,FLOOR-.01)),Vector((0,0,-1)),120)[0]
            result.append(None if hit is None else float(hit.z))
    return result

def build_single_original_ifc(city,pbr):
    sources=[o for o in city if o.get('survey_tile') in {'tile_20_28','tile_20_29'}]
    samples=[]
    for ob in sources:
        c,_=world_arrays(ob)
        mask=(c[:,2]>80)&(c[:,2]<390)&(np.linalg.norm(c[:,:2]-[127.5,155],axis=1)<55)
        samples.extend(c[mask].tolist())
    samples=np.array(samples);center=(samples[:,:2].min(0)+samples[:,:2].max(0))/2
    radius=float(np.linalg.norm(samples[:,:2]-center,axis=1).max())+1.
    before=base_probes(city,center);materials=[];triangles=[]
    for ob in sources:
        c,f=world_arrays(ob);mean=c[f].mean(axis=1)
        ids=np.flatnonzero((np.linalg.norm(mean[:,:2]-center,axis=1)<radius+5)&(c[f][:,:,2].max(axis=1)>FLOOR))
        material_offset=len(materials);materials.extend(ob.data.materials);uv=ob.data.uv_layers.active
        for index in ids:
            face=ob.data.polygons[int(index)]
            poly=[(Vector(c[v]),uv.data[l].uv.copy()) for v,l in zip(face.vertices,face.loop_indices)]
            poly=clip_polygon(poly,2,FLOOR,False)
            # Keep the official tile ownership at its measured boundary.
            if poly and min(p[0].z for p in poly)>54:
                poly=clip_polygon(poly,1,137.,ob['survey_tile']=='tile_20_28')
            for normal,offset in cylinder_planes(center,radius):poly=plane_clip(poly,normal,offset)
            # A scan triangle may span from the podium to Z300. Split the finish
            # boundaries explicitly so its low vertex cannot preserve a brown
            # photo material across the entire upper wall.
            parts=[clip_polygon(poly,2,65.,True)]
            upper=clip_polygon(poly,2,65.,False)
            parts.extend([clip_polygon(upper,2,385.,True),clip_polygon(upper,2,385.,False)])
            for part in parts:
                for tri in triangulate(part):triangles.append((tri,material_offset+face.material_index,face.use_smooth))
    assert triangles,'No original IFC tower was found at the measured coordinates'
    # Identify buried duplicate surfaces using multiple outside horizontal views.
    points=[p[0] for tri,_,_ in triangles for p in tri]
    indices=[(i*3,i*3+1,i*3+2) for i in range(len(triangles))]
    tree=BVHTree.FromPolygons(points,indices,all_triangles=True);keep=[];internal=0
    for i,(tri,mat,smooth) in enumerate(triangles):
        centroid=sum((p for p,_ in tri),Vector())/3
        if centroid.z<=65 or centroid.z>=385:keep.append((tri,mat,smooth));continue
        radial=Vector((centroid.x-center[0],centroid.y-center[1],0))
        if radial.length<.1:internal+=1;continue
        theta=math.atan2(radial.y,radial.x);visible=False
        # Never remove a surface exposed from any tested direction.
        for degrees in [0,-25,25,-55,55,-80,80]:
            angle=theta+math.radians(degrees);direction=Vector((math.cos(angle),math.sin(angle),0))
            for target in [centroid]+[centroid.lerp(v,.7) for v,_ in tri]:
                origin=target+direction*120
                hit,_,face,distance=tree.ray_cast(origin,-direction,120.02)
                if hit is None or face==i or (hit-target).length<.16:
                    visible=True;break
            if visible:break
        if visible:keep.append((tri,mat,smooth))
        else:internal+=1
    keep,envelope=measured_wall_envelope(keep)
    bm=bmesh.new();layer=bm.loops.layers.uv.new('Original measured UV');cache={};seen=set()
    for tri,mat,smooth in keep:
        keys=[tuple(round(v,5) for v in p) for p,_ in tri];signature=tuple(sorted(keys))
        if signature in seen or len(set(keys))<3:continue
        seen.add(signature);verts=[]
        for key,(point,_) in zip(keys,tri):
            if key not in cache:cache[key]=bm.verts.new(point)
            verts.append(cache[key])
        face=bm.faces.new(verts);face.material_index=mat;face.smooth=smooth
        for loop,(_,texcoord) in zip(face.loops,tri):loop[layer].uv=texcoord
    # Seal only closed wall openings exposed by removal of buried scan sheets.
    # Do not cap the original crown slots, podium or the Z40 ownership boundary.
    boundary={e for e in bm.edges if e.is_boundary};patched=0
    while boundary:
        seed=boundary.pop();component={seed};pending=[seed]
        while pending:
            edge=pending.pop()
            adjacent={a for v in edge.verts for a in v.link_edges if a in boundary}
            boundary.difference_update(adjacent);component.update(adjacent);pending.extend(adjacent)
        vertices={v for e in component for v in e.verts}
        closed=all(sum(e in component for e in v.link_edges)==2 for v in vertices)
        if closed and min(v.co.z for v in vertices)>65 and max(v.co.z for v in vertices)<385:
            result=bmesh.ops.holes_fill(bm,edges=list(component),sides=0)
            filled=result.get('faces',[]);patched+=len(filled)
            if filled:bmesh.ops.triangulate(bm,faces=filled)
    bm.normal_update()
    for face in bm.faces:
        point=face.calc_center_median();radial=Vector((point.x-center[0],point.y-center[1],0))
        if point.z>65 and abs(face.normal.z)<.8 and face.normal.dot(radial)<0:face.normal_flip()
        if 65<point.z<385:face.smooth=True
    bm.normal_update()
    for edge in bm.edges:
        if len(edge.link_faces)==2:
            edge.smooth=(all(65<f.calc_center_median().z<385 for f in edge.link_faces)
                         or edge.calc_face_angle()<math.radians(38))
    mesh=bpy.data.meshes.new('Official Two IFC | retained exterior');bm.to_mesh(mesh);bm.free()
    hero=bpy.data.objects.new('Hero Two IFC | official original exterior',mesh);bpy.context.collection.objects.link(hero)
    hero['survey_tile']='IFC_OFFICIAL_EXTERIOR';hero['geometry_origin']='Official measured wall outline and original crown retained; curtain wall extended into the podium'
    for mat in materials:mesh.materials.append(mat)
    # Unify only the tower's upper facade finish; retain the measured geometry.
    # The former photo atlases had strongly different baked lighting on overlapping sheets.
    clean=bpy.data.materials.new('Official IFC | uniform silver blue curtain wall');clean.use_nodes=True
    shader=clean.node_tree.nodes.get('Principled BSDF');shader.inputs['Metallic'].default_value=.18
    node=clean.node_tree.nodes.new('ShaderNodeGroup');node.node_tree=pbr
    node.inputs['Photo'].default_value=(.22,.265,.30,1)
    darken=clean.node_tree.nodes.new('ShaderNodeVectorMath');darken.operation='SCALE';darken.inputs['Scale'].default_value=.82
    tint=clean.node_tree.nodes.new('ShaderNodeVectorMath');tint.operation='MULTIPLY';tint.inputs[1].default_value=(.96,1.,1.035)
    clean.node_tree.links.new(node.outputs['Base Color'],darken.inputs[0]);clean.node_tree.links.new(darken.outputs[0],tint.inputs[0])
    clean.node_tree.links.new(tint.outputs[0],shader.inputs['Base Color'])
    for output,input_name in [('Roughness','Roughness'),('Specular','Specular IOR Level'),('Coat Weight','Coat Weight'),('Normal','Normal'),('Coat Normal','Coat Normal')]:
        clean.node_tree.links.new(node.outputs[output],shader.inputs[input_name])
    shader.inputs['Coat Roughness'].default_value=.18;mesh.materials.append(clean);clean_index=len(mesh.materials)-1
    metal=bpy.data.materials.new('Official IFC | original crown silver');metal.use_nodes=True
    m=metal.node_tree.nodes.get('Principled BSDF');m.inputs['Base Color'].default_value=(.43,.48,.52,1)
    m.inputs['Metallic'].default_value=.75;m.inputs['Roughness'].default_value=.30
    mesh.materials.append(metal);crown_index=len(mesh.materials)-1
    for face in mesh.polygons:
        height=sum(mesh.vertices[v].co.z for v in face.vertices)/len(face.vertices)
        if height>385:face.material_index=crown_index
        else:face.material_index=clean_index
    cleanup_radius=radius+24;cleanup_planes=list(cylinder_planes(center,cleanup_radius));records=[]
    podium=preserved_podium(sources,center,cleanup_radius,envelope['base_outline_xy'],materials)
    foundation=solid_foundation(center,envelope['base_outline_xy'],clean)
    for ob in city:
        if ob.type!='MESH':continue
        c,f=world_arrays(ob);face_min=c[f].min(1);face_max=c[f].max(1)
        distance=np.linalg.norm(np.maximum(np.maximum(face_min[:,:2]-center,center-face_max[:,:2]),0),axis=1)
        candidates=np.flatnonzero((distance<cleanup_radius)&(face_max[:,2]>FLOOR))
        if not len(candidates):continue
        bm=bmesh.new();bm.from_mesh(ob.data);bm.faces.ensure_lookup_table();uv=bm.loops.layers.uv.active
        inverse=ob.matrix_world.inverted();modified=0;reused={};cut_faces=[]
        for face in [bm.faces[int(i)] for i in candidates]:
            poly=[(ob.matrix_world@l.vert.co,l[uv].uv.copy()) for l in face.loops]
            low=clip_polygon(poly,2,FLOOR,True);inside=clip_polygon(poly,2,FLOOR,False);outside=[]
            for normal,offset in cleanup_planes:
                outside.append(plane_clip(inside,normal,offset,False));inside=plane_clip(inside,normal,offset,True)
                if len(inside)<3:break
            if len(inside)<3:continue
            for l,(point,_) in zip(face.loops,poly):reused.setdefault(tuple(round(v,6) for v in point),l.vert)
            mat=face.material_index;smooth=face.smooth;bm.faces.remove(face);modified+=1
            for part in [low]+outside:
                for tri in triangulate(part):
                    verts=[]
                    for point,_ in tri:
                        key=tuple(round(v,6) for v in point)
                        if key not in reused:reused[key]=bm.verts.new(inverse@point)
                        verts.append(reused[key])
                    if len(set(verts))<3:continue
                    try:new=bm.faces.new(verts)
                    except ValueError:
                        # Clipping coplanar street triangles at Z12 may produce
                        # the same existing boundary triangle; retain it once.
                        if any(set(existing.verts)==set(verts) for existing in verts[0].link_faces):continue
                        raise
                    new.material_index=mat;new.smooth=smooth
                    for l,(_,texcoord) in zip(new.loops,tri):l[uv].uv=texcoord
        dead=[v for v in bm.verts if not v.link_faces and (ob.matrix_world@v.co).z>FLOOR and math.hypot((ob.matrix_world@v.co).x-center[0],(ob.matrix_world@v.co).y-center[1])<cleanup_radius]
        removed_vertices=len(dead)
        if dead:bmesh.ops.delete(bm,geom=dead,context='VERTS')
        bm.normal_update();bm.to_mesh(ob.data);bm.free();ob.data.update()
        if modified:
            record=dict(tile=ob.get('survey_tile',ob.name),removed_original_faces=modified,removed_original_vertices=removed_vertices)
            records.append(record);print('[OLD IFC Z12 CROP]',record,flush=True)
    bpy.context.view_layer.update();after=base_probes(city,center);errors=[]
    for a,b in zip(before,after):
        assert (a is None)==(b is None),'Original street coverage changed below Z12'
        if a is not None:errors.append(abs(a-b))
    assert max(errors,default=0)<.002,'Original street geometry moved below Z12'
    city.extend([hero,podium,foundation]);bpy.context.view_layer.update()
    assert sum(r['removed_original_vertices'] for r in records)>0,'No old tower vertices removed: alignment error'
    assert len([o for o in city if o.get('survey_tile')=='IFC_OFFICIAL_EXTERIOR'])==1
    report=dict(center_xy=center.tolist(),tower_radius_m=radius,cleanup_radius_m=cleanup_radius,protected_z_max_m=FLOOR,
        source='Single exterior extracted from the original official IFC; no square procedural replacement',
        removed_buried_duplicate_triangles=internal,wall_repair=envelope,patched_closed_wall_openings=patched,cleanup=records,base_probe_max_difference_m=max(errors,default=0),
        ifc_objects=[dict(name=hero.name,vertices=len(mesh.vertices),faces=len(mesh.polygons),geometry_origin=hero['geometry_origin'])],
        podium_objects=[dict(name=o.name,vertices=len(o.data.vertices),faces=len(o.data.polygons)) for o in [podium,foundation]],
        foundation_bottom_m=FOUNDATION_BOTTOM,foundation_top_m=PODIUM_TOP,glass_brightness_scale=.82,glass_tint=[.96,1.,1.035],
        finish='Continuous clean curtain wall to the podium, 18 percent darker with a restrained cool tint. Original mall retained outside the tower core; original streets below Z12 protected.')
    (Path(__file__).resolve().parents[1]/'reports/ifc_clean_single_exterior.json').write_text(json.dumps(report,indent=2)+'\n')
    print('[SINGLE OFFICIAL IFC]',report,flush=True)
    return report
