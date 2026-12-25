"""Local final polish; no world or accepted facade group edits."""
import bpy,bmesh,math,json
from pathlib import Path

def cleanup_crown_float(city,camera):
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    scene=bpy.context.scene;scene.frame_set(330);bpy.context.view_layer.update()
    mask=bpy.data.images.get('harbour_land_mask.png');removed=[]
    import numpy as np
    pix=np.empty(len(mask.pixels),dtype=np.float32);mask.pixels.foreach_get(pix)
    land=pix.reshape(mask.size[1],mask.size[0],4)[:,:,0]
    for ob in city:
        if ob.type!='MESH' or not ob.get('survey_tile','').startswith('tile_'):continue
        corners=[world_to_camera_view(scene,camera,ob.matrix_world@Vector(v)) for v in ob.bound_box]
        if min(v.x for v in corners)>.12 or max(v.x for v in corners)<-.05:continue
        bm=bmesh.new();bm.from_mesh(ob.data);seen=set();drop=[]
        for face in bm.faces:
            if face in seen:continue
            center=ob.matrix_world@face.calc_center_median();screen=world_to_camera_view(scene,camera,center)
            if not(-.02<screen.x<.12 and 0<screen.y<1 and screen.z>0 and center.z>12):continue
            group={face};todo=[face]
            while todo and len(group)<301:
                f=todo.pop()
                for e in f.edges:
                    for other in e.link_faces:
                        if other not in group:group.add(other);todo.append(other)
            seen.update(group)
            if todo or len(group)>300:continue
            pts=[ob.matrix_world@v.co for f in group for v in f.verts]
            span=max(max(v[i] for v in pts)-min(v[i] for v in pts) for i in range(3))
            ix=int((center.x+4800)/2);iy=int((center.y+1400)/2)
            if not drop and len(group)<=8 and min(v.z for v in pts)>15 and span<3 and 0<=ix<mask.size[0] and 0<=iy<mask.size[1] and land[iy,ix]<.1:
                drop.extend(group)
        if drop:
            count=len(set(drop));bmesh.ops.delete(bm,geom=list(set(drop)),context='FACES');bm.to_mesh(ob.data)
            removed.append(dict(tile=ob['survey_tile'],faces=count))
        bm.free()
        if removed:break
    print('[LEFT WATER FLOAT CHECK]',removed,flush=True)

def polish(city):
    hero=next(o for o in city if o.get('survey_tile')=='IFC_OFFICIAL_EXTERIOR')
    glass=bpy.data.materials.get('Official IFC | uniform silver blue curtain wall')
    scale=next(n for n in glass.node_tree.nodes if n.type=='VECT_MATH' and n.operation=='SCALE');scale.inputs['Scale'].default_value=.82*.9
    from ifc_curtain import fit_curtain
    fit_curtain(hero)
    hill=[];pier=[]
    for ob in city:
        tile=ob.get('survey_tile','');corners=[ob.matrix_world@__import__('mathutils').Vector(p) for p in ob.bound_box]
        is_hill=tile not in ['IFC_CROWN_FINS'] and max(p.x for p in corners)<-2300 and min(p.y for p in corners)<300
        is_pier=tile in {'tile_20_29','tile_20_30'}
        if not(is_hill or is_pier):continue
        if is_hill:
            for mod in list(ob.modifiers):
                if mod.type=='DECIMATE':ob.modifiers.remove(mod)
            for face in ob.data.polygons:
                if .15<abs(face.normal.z)<.98:face.use_smooth=True
            hill.append(tile)
        if is_pier:pier.append(tile)
        for slot in ob.material_slots:
            if not slot.material or not slot.material.use_nodes:continue
            slot.material=slot.material.copy();t=slot.material.node_tree;shader=next((n for n in t.nodes if n.type=='BSDF_PRINCIPLED'),None)
            if shader is None:continue
            if is_hill:
                rough=t.nodes.new('ShaderNodeMath');rough.operation='MAXIMUM';rough.inputs[1].default_value=.88
                if shader.inputs['Roughness'].is_linked:t.links.new(shader.inputs['Roughness'].links[0].from_socket,rough.inputs[0])
                tex=next((n for n in t.nodes if n.type=='TEX_IMAGE' and n.image),None)
                if tex:
                    rgb=t.nodes.new('ShaderNodeSeparateColor');t.links.new(tex.outputs['Color'],rgb.inputs[0])
                    green=t.nodes.new('ShaderNodeMath');green.operation='GREATER_THAN';t.links.new(rgb.outputs['Green'],green.inputs[0]);t.links.new(rgb.outputs['Red'],green.inputs[1])
                    blue=t.nodes.new('ShaderNodeMath');blue.operation='GREATER_THAN';t.links.new(rgb.outputs['Green'],blue.inputs[0]);t.links.new(rgb.outputs['Blue'],blue.inputs[1])
                    gate=t.nodes.new('ShaderNodeMath');gate.operation='MULTIPLY';t.links.new(green.outputs[0],gate.inputs[0]);t.links.new(blue.outputs[0],gate.inputs[1])
                    mix=t.nodes.new('ShaderNodeMixRGB');t.links.new(gate.outputs[0],mix.inputs[0])
                    if shader.inputs['Roughness'].is_linked:t.links.new(shader.inputs['Roughness'].links[0].from_socket,mix.inputs[1])
                    t.links.new(rough.outputs[0],mix.inputs[2]);t.links.new(mix.outputs[0],shader.inputs['Roughness'])
                    inv=t.nodes.new('ShaderNodeMath');inv.operation='SUBTRACT';inv.inputs[0].default_value=1;t.links.new(gate.outputs[0],inv.inputs[1])
                    coat=t.nodes.new('ShaderNodeMath');coat.operation='MULTIPLY'
                    if shader.inputs['Coat Weight'].is_linked:t.links.new(shader.inputs['Coat Weight'].links[0].from_socket,coat.inputs[0])
                    t.links.new(inv.outputs[0],coat.inputs[1]);t.links.new(coat.outputs[0],shader.inputs['Coat Weight'])
            if is_pier:
                # Only low horizontal pier concrete, not IFC or building facades.
                g=t.nodes.new('ShaderNodeNewGeometry');n=t.nodes.new('ShaderNodeSeparateXYZ');z=t.nodes.new('ShaderNodeSeparateXYZ');t.links.new(g.outputs['Normal'],n.inputs[0]);t.links.new(g.outputs['Position'],z.inputs[0])
                a=t.nodes.new('ShaderNodeMath');a.operation='GREATER_THAN';a.inputs[1].default_value=.8;t.links.new(n.outputs['Z'],a.inputs[0])
                b=t.nodes.new('ShaderNodeMath');b.operation='LESS_THAN';b.inputs[1].default_value=25;t.links.new(z.outputs['Z'],b.inputs[0])
                mask=t.nodes.new('ShaderNodeMath');mask.operation='MULTIPLY';t.links.new(a.outputs[0],mask.inputs[0]);t.links.new(b.outputs[0],mask.inputs[1])
                amount=t.nodes.new('ShaderNodeMath');amount.operation='MULTIPLY_ADD';amount.inputs[1].default_value=-.15;amount.inputs[2].default_value=1;t.links.new(mask.outputs[0],amount.inputs[0])
                dark=t.nodes.new('ShaderNodeVectorMath');dark.operation='SCALE'
                if shader.inputs['Base Color'].is_linked:t.links.new(shader.inputs['Base Color'].links[0].from_socket,dark.inputs[0])
                t.links.new(amount.outputs[0],dark.inputs['Scale']);t.links.new(dark.outputs[0],shader.inputs['Base Color'])
    print('[LOCAL POLISH]',dict(hill_tiles=hill,pier_tiles=pier,ifc_faces=len(hero.data.polygons),base_glass_scale=.738),flush=True)
