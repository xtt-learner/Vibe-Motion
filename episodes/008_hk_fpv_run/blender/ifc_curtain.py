"""Two IFC only. Fit the glass, ribs and roof comb to the survey sections."""
import json
import math
import bmesh
import bpy
import numpy as np

CENTER = np.array([127.94384765625, 154.92800903320312])
N = 96
# Survey corners point along ~11, 101, 191 and 281 degrees. The narrow
# angular intervals form the *side walls* of each vertical reveal.
LOCAL = (np.arange(N)-3+12)%24-12
DIST = np.abs(LOCAL)
ANG = np.array([0,5.25,5.95,8.50,9.20,14.35,18.7,23.05,27.45,31.85,36.25,40.65,45.])
AZ = np.radians((np.arange(N)-LOCAL)*3.75 + np.sign(LOCAL)*ANG[DIST])
DIR = np.column_stack((np.cos(AZ), np.sin(AZ)))
TAN = np.column_stack((-np.sin(AZ), np.cos(AZ)))
FLOORS = np.linspace(38,398,87)
STEPS = (56,70,79)
REVEAL = np.isin(LOCAL, [-4,-3,-2,1,2,3])
JAMB = np.isin(LOCAL, [-4,-2,1,3])
BACK = np.isin(LOCAL, [-3,2])


def measured_sections(mesh):
    co = np.empty(len(mesh.vertices)*3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    zs = np.r_[38., 65., np.arange(66., 385., 2.)]
    radii = []
    for z in zs:
        xy = co[abs(co[:, 2]-z) < .0001, :2] - CENTER
        assert len(xy) >= N, ("Missing IFC section", z, len(xy))
        a = np.arctan2(xy[:, 1], xy[:, 0])
        radii.append(np.interp(AZ, a, np.linalg.norm(xy, axis=1), period=2*np.pi))
    # Filter the survey before fitting the structural returns. Never average
    # normals or radii across a setback, corner pier or reveal.
    r = np.array(radii)
    podium = r[0].copy()
    for _ in range(3):
        r[2:-1] = (r[1:-2]+2*r[2:-1]+r[3:]) / 4
        r = (np.roll(r, 1, axis=1)+2*r+np.roll(r, -1, axis=1)) / 4
    print("[IFC measured radii]", [(int(z), round(float(row.mean()),2))
          for z,row in zip(zs,r) if z in (38,100,200,300,350,370,380,384)], flush=True)

    # Hold each run of glazing plumb. The survey's smooth upper taper is
    # redistributed into flat terraces at the floors seen in the orbit.
    shaft = np.median(r[(zs>=90)&(zs<=308)], axis=0)
    wing = np.interp(DIST,[0,1,2,3,4,6,9,12],[.66,.66,.76,1,1,1,.78,.65])
    ribs = np.interp(DIST,[0,1,2,3,4,5,9,12],[.18,.12,0,0,1.35,1.02,.25,0])
    depth = (0.,1.60,4.86,8.04)

    def radius(z, below=False):
        tier = np.searchsorted(FLOORS[list(STEPS)],z,side='left' if below else 'right')
        shaped = shaft + ribs - depth[tier]*wing
        # Measure the inset from each adjacent pier, including above a step.
        # A fixed radial cut into the shaft made a deep, permanently shaded slot.
        for side in (-1,1):
            shaped[LOCAL==2*side] = shaped[LOCAL==side] - .72
            shaped[LOCAL==3*side] = shaped[LOCAL==4*side] - .72
        if z<65:
            return podium + (shaped-podium)*(z-38)/27
        if z<=FLOORS[79]:
            return shaped
        # Round only the very last storeys and the exposed blade tips.
        crown = np.interp(z,[FLOORS[79],381,390,398,402,408,415],
                          [0,.06,.29,.57,.64,.84,1.])
        return shaped*(1-crown) + (r[-1]*.61)*crown
    for floor in STEPS:
        z = FLOORS[floor]
        step = radius(z,True)-radius(z)
        print('[IFC SETBACK]',round(float(z),2),'m / recess range',
              round(float(step.min()),2), round(float(step.max()),2),flush=True)
    return radius


def make_palette():
    """Only shading lives here. A cached scene can rebind these materials by role."""
    mats = []

    def material(name, rgb, metallic, roughness, coat=0, glow=0, clear=0,
                 lamp=(1.,.73,.46)):
        m = bpy.data.materials.new("Two IFC | "+name)
        m['ifc_role'] = name
        m.use_nodes = True
        t = m.node_tree
        p = t.nodes.get("Principled BSDF")
        p.inputs['Base Color'].default_value = (*rgb,1)
        p.inputs['Metallic'].default_value = metallic
        p.inputs['Roughness'].default_value = roughness
        p.inputs['Coat Weight'].default_value = coat
        p.inputs['Coat Roughness'].default_value = .052
        if glow:
            p.inputs['Emission Color'].default_value = (*lamp,1)
            p.inputs['Emission Strength'].default_value = glow
            m.cycles.emission_sampling = 'NONE'
        if clear:
            mix = t.nodes.new('ShaderNodeMixShader')
            mix.inputs[0].default_value = clear
            t.links.new(p.outputs[0],mix.inputs[1])
            t.links.new(t.nodes.new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[2])
            t.links.new(mix.outputs[0],t.nodes.get('Material Output').inputs['Surface'])
        mats.append(m)
        return len(mats)-1

    glass = [material('Low-e pane '+str(i),(.27*k,.435*k,.59*k),.32,.158+i*.009,.16,clear=.28)
             for i,k in enumerate((.94,1,1.06))]
    # Let panes picking up the upper hemisphere read as silver-blue coated
    # glass while keeping reflected buildings dark below the horizon.
    for i,slot in enumerate(glass):
        tree = mats[slot].node_tree
        bsdf = tree.nodes.get("Principled BSDF")
        bsdf.inputs['Coat Roughness'].default_value = .16
        bsdf.inputs['Specular IOR Level'].default_value = .35
        geo = tree.nodes.new("ShaderNodeNewGeometry")
        reflected = tree.nodes.new("ShaderNodeVectorMath")
        reflected.operation = "REFLECT"
        tree.links.new(geo.outputs["Incoming"],reflected.inputs[0])
        tree.links.new(geo.outputs["Normal"],reflected.inputs[1])
        sep = tree.nodes.new("ShaderNodeSeparateXYZ")
        tree.links.new(reflected.outputs[0],sep.inputs[0])
        tint = tree.nodes.new("ShaderNodeValToRGB")
        tint.color_ramp.interpolation = 'EASE'
        z = tree.nodes.new("ShaderNodeMath")
        z.operation = 'MULTIPLY_ADD'
        z.inputs[1].default_value = -1.55
        z.inputs[2].default_value = .43
        tree.links.new(sep.outputs['Z'],z.inputs[0])
        tree.links.new(z.outputs[0],tint.inputs[0])
        k = (.95,1.,1.05)[i]
        # Lift the cool skylight in the coating without increasing the specular lobe.
        for stop,col in zip(tint.color_ramp.elements,[(.103,.166,.221),(.40,.645,.865)]):
            stop.color = (*(k*x for x in col),1)
        tree.links.new(tint.outputs[0],bsdf.inputs['Base Color'])
    silver = material('Silver anodized spines',(.49,.56,.61),.67,.32,.10)
    trim = material('Satin mullions',(.26,.33,.39),.58,.33)
    jamb = material('Brushed corner returns',(.31,.393,.46),.28,.41)
    recessed = material('Recessed blue glazing',(.155,.231,.30),.24,.215,.09,clear=.30)
    mats[recessed].node_tree.nodes.get('Principled BSDF').inputs['Coat Roughness'].default_value = .18
    shadow = material('Recessed plant',(.016,.026,.042),.42,.33)
    joint = material('Dark gasket',(.028,.053,.081),.58,.2)
    slab = material('Spandrel',(.081,.124,.16),.38,.29,.12)
    # Correlated warm offices and softer ivory meeting rooms behind the low-e panes.
    # Keep each tenant's colour together, with a brighter ceiling than the blinds.
    blinds = [[material(f'Interior {zone}.{i}',(.035,.047,.059),.08,.62,glow=v,lamp=lamp)
               for i,v in enumerate((0,.16,1.18,2.48,3.68))]
              for zone,lamp in enumerate(((1.,.584,.29),(1.,.70,.405),(1.,.806,.586)))]
    return mats, (glass, silver, trim, jamb, recessed, shadow, joint, slab, blinds)


def fit_curtain(hero):
    radius = measured_sections(hero.data)
    mats, layout = make_palette()
    hero['ifc_palette_layout'] = json.dumps(layout)
    glass, silver, trim, jamb, recessed, shadow, joint, slab, blinds = layout
    verts, faces, indices, smooth = [], [], [], []

    def row(z, offset=0, below=False):
        xy = CENTER + (radius(z,below)+offset)[:,None]*DIR
        n = len(verts)
        verts.extend(np.column_stack((xy,np.full(N,z))).tolist())
        return np.arange(n,n+N)

    def face(ids, mat, soft=False):
        faces.append(tuple(ids))
        indices.append(mat)
        smooth.append(soft)

    def wrap(lo,hi,mat,soft=False):
        for i in range(N):
            j = (i+1)%N
            slot = mat[i] if isinstance(mat,list) else mat
            face((lo[i],lo[j],hi[j],hi[i]),slot,soft and not REVEAL[i] and LOCAL[i] not in (-1,0))

    def band(z,h,depth,mat,inset=-.065):
        low,high = row(z,depth),row(z+h,depth)
        wrap(row(z,inset),low,mat)
        wrap(low,high,mat,True)
        wrap(high,row(z+h,inset),mat)

    # Use one continuous watertight optical surface, with actual recessed rooms.
    rng = np.random.default_rng(8028)
    detail = np.random.default_rng(1508)
    offices = np.random.default_rng(248)
    floors = FLOORS
    panes = row(38)
    plant = {21,22,48,49,70,71,85}
    for f,(z,top) in enumerate(zip(floors, floors[1:])):
        edge = f+1 in STEPS
        above = row(top,below=edge)
        # The dark rubber gasket belongs only at the transom. Let the actual
        # set-back windows transmit the same occupied floors as the front wall.
        bays = rng.choice(glass,N,p=[.18,.64,.18])
        bays[JAMB] = jamb
        bays[BACK] = recessed
        wrap(panes,above,bays.tolist(),True)
        panes = above
        if edge:
            # Connect the two footprints with a real roof deck and raised
            # folded edge. The upper curtain starts at the inner parapet.
            panes = row(top)
            wrap(above,panes,slab)
            band(top-.20,.19,.19,trim)
            band(top-.36,.15,.125,joint)
        if f in plant:
            wrap(row(z,-.36),row(top,-.36,edge),shadow)
            for y in np.linspace(z+.35,top-.24,7):
                band(y,.095,.056,joint)
        else:
            # Shared banks of blinds, interrupted by partitions, behind the reflective layer.
            lit = f%17 in (1,4,8,11,15) or f in (66,77,81)
            rooms, tones = [], []
            while len(rooms)<N:
                tint = rng.choice([0,1,2,3,4],p=[.13,.08,.14,.42,.23] if lit else [.88,.12,0,0,0])
                run = int(rng.integers(3,10))
                rooms.extend([int(tint)]*run)
                tones.extend([int(offices.choice(3,p=[.30,.48,.22]))]*run)
            wrap(row(z,-.86),row(top,-.86,edge),shadow)
            # Separate the warm ceiling line, shaded work area and blinds.
            # Narrow partitions break the continuous bright rectangle of a lit floor.
            levels = [max(0,min(4,k+int(detail.choice([-1,0,1],p=[.22,.58,.20])))) if k>=2 else k
                      for k in rooms[:N]]
            wrap(row(z+1.15,-.76),row(top-1.14,-.76),
                 [blinds[t][max(0,k-1)] for t,k in zip(tones,levels)])
            wrap(row(top-1.14,-.77),row(top-.62,-.77),
                 [blinds[t][k] for t,k in zip(tones,levels)])
            if lit:
                a,b = row(z+1.14,-.51),row(top-.61,-.51)
                for i in range(N):
                    j = (i+1)%N
                    if levels[i]<2:
                        continue
                    left = detail.uniform(.09,.81)
                    q = len(verts)
                    for line,t in [(a,left),(a,left+.09),(b,left+.09),(b,left)]:
                        verts.append(tuple((1-t)*np.array(verts[line[i]])+t*np.array(verts[line[j]])))
                    face(range(q,q+4),joint)
        band(z,.32,.039,slab)
        band(z+.32,.082,.085,joint)
        band(z+.41,.092,.098,trim)
    face(panes,shadow)
    band(397.52,.85,.24,silver)
    band(38,.76,.41,trim,inset=-.9)
    # Recessed roof plant and radial screened services visible through the open comb.
    wrap(row(398.04,-3.9),row(401.4,-3.9),shadow)
    face(row(401.4,-3.9),joint)
    for y in [398.4,399.2,400.,400.8,401.38]:
        band(y,.14,-3.62,trim,inset=-4.05)

    def spine(i,stations,mat):
        prev = None
        for z,width,front,back in stations:
            center = CENTER+DIR[i]*radius(z,below=z==stations[-1][0])[i]
            q = len(verts)
            for d,w in ((back,-1),(front,-1),(front,1),(back,1)):
                verts.append((*list(center+DIR[i]*d+TAN[i]*w*width*.5),z))
            if prev is None:
                face((q+3,q+2,q+1,q),mat)
            else:
                for k in range(4):
                    j=(k+1)%4
                    face((prev+k,prev+j,q+j,q+k),mat)
            prev=q
        face(range(prev,prev+4),mat)

    for i in range(N):
        main = DIST[i] in (1,4)
        fin = DIST[i]%2==0
        width, projection = (.31,.32) if main else ((.152,.275) if fin else (.091,.164))
        if DIST[i] in (2,3):
            width,projection = .105,.115
        # Terminate each run at its own parapet. A single sloping extrusion
        # would visibly bridge the terraces during the orbit.
        for start,end in zip((0,*STEPS),(*STEPS,len(floors)-1)):
            stations = [(z,width,projection,-.19) for z in floors[start:end+1]]
            if end in STEPS:
                spine(i,stations,silver if main else trim)
        if fin:
            height = 413.4+1.6*math.cos(4*AZ[i])
            for z in [399.2,402,405,408,410,height]:
                w = (.56 if main else .36)*(1-.22*(z-398)/17)
                stations.append((z,w,projection,-1.52 if main else -.96))
        spine(i,stations,silver if main else trim)
        if fin:
            spine(i,[(398,.41,-1.1,-4.5),(398.65,.41,-1.1,-4.5)],trim)
            spine(i,[(398.66,.28,-2.52,-3.1),(402.5,.28,-2.52,-3.1)],silver)
    # Keep everything through the approved podium line. Remove the superseded
    # upper skin before joining the new, measured envelope to this same object.
    mesh = bpy.data.meshes.new('Two IFC | fitted glazing and open crown')
    mesh.from_pydata(verts,[],faces)
    for m in mats:
        mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index',np.asarray(indices,dtype=np.int32))
    mesh.polygons.foreach_set('use_smooth',np.asarray(smooth,dtype=bool))
    mesh.update()
    assert not mesh.validate(verbose=True)
    bm = bmesh.new()
    bm.from_mesh(hero.data)
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.z>38.0001],context='VERTS')
    base_faces = len(bm.faces)
    offset = len(hero.data.materials)
    for m in mats:
        hero.data.materials.append(m)
    bm.from_mesh(mesh)
    for f in bm.faces:
        if any(v.co.z>38.0001 for v in f.verts) or all(v.co.z==38. for v in f.verts):
            f.material_index += offset
    bm.normal_update()
    bm.to_mesh(hero.data)
    bm.free()
    bpy.data.meshes.remove(mesh)
    hero.data.update()
    hero['geometry_origin']='Survey-based shaft with three fitted setbacks, recessed corner reveals and open fins. Original base through 38m.'
    print('[IFC curtain]',base_faces,'base faces retained;',len(faces),'detail faces;',N,'mullions;',N//2,'blades',flush=True)
