"""PX4 x500_base (SDF + DAE/STL) plus the payload in sensors.py -> raw GLB, posed as in the SDF."""
import sys, numpy as np, trimesh, collada, fast_simplification
import xml.etree.ElementTree as ET
from PIL import Image
from trimesh.transformations import euler_matrix, rotation_matrix
from trimesh.visual.material import PBRMaterial
from trimesh.visual import TextureVisuals
R=sys.argv[1]; OUT=sys.argv[2]
def pose(e):
    t=e.find('pose') if e is not None else None
    v=[float(x) for x in t.text.split()] if t is not None else [0]*6
    M=euler_matrix(*v[3:],axes='sxyz'); M[:3,3]=v[:3]; return M
# name: (target tris, rgb, metallic, roughness)
MAT={'LandingFoam':(2500,(.06,.065,.07),0,.95),'LandingRubber':(1500,(.02,.02,.02),0,.9),
 'CarbonFiber':(None,None,.25,.42),'Metal':(7000,(.55,.56,.58),.9,.35),
 'RailsRubber':(3000,(.04,.04,.04),0,.9),'FMUK66':(16000,(.85,.86,.87),0,.5),
 'RailsAntennaHolder':(2500,(1,.36,.03),0,.55),'LandingPlastic':(14000,(.2,.21,.22),0,.6),
 'FMURubber':(1800,(1,.36,.03),0,.7),
 'Material.003':(2000,(.25,.25,.26),.8,.4),'Material.002':(None,(.03,.03,.03),.5,.4),
 'Material.001':(None,(.55,.56,.58),.9,.3),'Prop':(5000,(.025,.027,.03),.1,.38)}
cf=Image.open(R+'/meshes/CF.png').convert('RGB')
def finish(v,f,name,uv=None):
    n,rgb,m,r=MAT[name]
    if uv is not None:
        mat=PBRMaterial(name=name,baseColorTexture=cf,metallicFactor=m,roughnessFactor=r)
        me=trimesh.Trimesh(v,f,process=False,visual=TextureVisuals(uv=uv,material=mat))
        n0=me.face_normals; me.vertex_normals=np.repeat(n0,3,axis=0)   # flat plates/tubes: refined below
        return me
    me=trimesh.Trimesh(v,f,process=True); me.merge_vertices()
    if n and len(me.faces)>n:
        a,b=fast_simplification.simplify(me.vertices.astype('f4'),me.faces,target_count=n,agg=4)
        me=trimesh.Trimesh(a,b,process=True)
    print(name,len(f),'->',len(me.faces))
    me=trimesh.graph.smooth_shade(me,angle=np.radians(35))
    _=me.vertex_normals
    me.visual=TextureVisuals(material=PBRMaterial(name=name,baseColorFactor=[int(255*c) for c in rgb]+[255],metallicFactor=m,roughnessFactor=r))
    return me
def crease(v,cos=np.cos(np.radians(35))):
    """corner normals averaged over faces sharing a position within 35deg"""
    from collections import defaultdict
    t=v.reshape(-1,3,3); c=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); L=np.linalg.norm(c,axis=1,keepdims=True); n=c/np.maximum(L,1e-20)
    _,inv=np.unique(np.round(v*1e5).astype(int),axis=0,return_inverse=True); inv=inv.reshape(-1)
    d=defaultdict(list)
    for i,k in enumerate(inv): d[k].append(i//3)
    o=np.empty_like(v)
    for i,k in enumerate(inv):
        fs=np.array(d[k]); w=n[fs]@n[i//3]>cos; s=c[fs[w]].sum(0); o[i]=s/max(np.linalg.norm(s),1e-20)
    return o
def load(uri):
    p=R+'/'+uri.split('x500_base/')[1]
    if p.endswith('.stl'):
        m=trimesh.load(p); return [('Prop',finish(m.vertices,m.faces,'Prop'))]
    out=[]
    for g in collada.Collada(p,ignore=[collada.DaeError]).scene.objects('geometry'):
        for q in g.primitives():
            if 'Triangle' not in type(q).__name__: continue
            v=q.vertex[q.vertex_index].reshape(-1,3).astype(float); f=np.arange(len(v)).reshape(-1,3); nm=q.material.name
            if nm=='CarbonFiber':
                uv=q.texcoordset[0][q.texcoord_indexset[0]].reshape(-1,2)
                me=finish(v,f,nm,uv); me.vertex_normals=crease(v)
            else: me=finish(v,f,nm)
            out.append((nm,me))
    return out
import sensors
model=ET.parse(R+'/model.sdf').getroot().find('model')
sc=trimesh.Scene(); g=sc.graph; cache={}
g.update('x500',g.base_frame,matrix=rotation_matrix(-np.pi/2,[1,0,0]))  # Z-up -> Y-up
for link in model.findall('link'):
    ln=link.get('name'); g.update(ln,'x500',matrix=pose(link))
    for vis in link.findall('visual'):
        mesh=vis.find('geometry/mesh')
        if mesh is None: continue
        uri=mesh.find('uri').text.strip(); s=[float(x) for x in mesh.find('scale').text.split()]
        if uri not in cache: cache[uri]=load(uri)
        M=pose(vis)@np.diag(s+[1])
        for nm,me in cache[uri]:
            key=uri.split('/')[-1]+':'+nm
            if key not in sc.geometry: sc.geometry[key]=me
            g.update(f"{vis.get('name')}:{nm}",ln,matrix=M,geometry=key)
    print(ln,pose(link)[:3,3])
def put(node,key,me,M=np.eye(4)):
    sc.geometry[key]=me; sc.graph.update(key,node,matrix=M,geometry=key)
for name,fn in sensors.PARTS.items():
    g.update(name,'base_link',matrix=np.eye(4))
    for k,me in fn().meshes(): put(name,name+':'+k,me)
def dae(path):
    c=collada.Collada(path,ignore=[collada.DaeError]); u=c.assetInfo.unitmeter or 1
    for q in (q for o in c.scene.objects('geometry') for q in o.primitives()):
        if 'Poly' in type(q).__name__: q=q.triangleset()
        if 'Triangle' not in type(q).__name__: continue
        uv=q.texcoordset[0][q.texcoord_indexset[0]].reshape(-1,2) if q.texcoordset else None
        yield q.vertex[q.vertex_index].reshape(-1,3).astype(float)*u,uv
P=R+'/../'
v,uv=next(dae(P+'lidar_2d_v2/meshes/lidar_2d_v2.dae')); f=np.arange(len(v)).reshape(-1,3)
me=trimesh.Trimesh(v,f,process=False,visual=TextureVisuals(uv=uv,material=PBRMaterial(name='Lidar',baseColorTexture=Image.open(P+'lidar_2d_v2/meshes/lidar_2d_v2.jpg').convert('RGB'),metallicFactor=.1,roughnessFactor=.4)))
me.vertex_normals=crease(v); g.update('lidar_2d','base_link',matrix=sensors.LIDAR_POSE); put('lidar_2d','lidar_2d:mesh',me)
vs=[v for v,_ in dae(P+'LW20/meshes/LW20.dae')]; v=np.concatenate(vs); MAT['Lw20']=(5000,)+sensors.MATS['Lw20']
g.update('lw20_rangefinder','base_link',matrix=sensors.LW20_POSE); put('lw20_rangefinder','lw20:mesh',finish(v,np.arange(len(v)).reshape(-1,3),'Lw20'))
# clearance: everything static near the prop plane must stay outside the swept discs
for n in list(sensors.PARTS)+['lidar_2d']:
    for k,me in sc.geometry.items():
        if not k.startswith(n): continue
        w=me.vertices+(sensors.LIDAR_POSE[:3,3] if n=='lidar_2d' else 0); near=w[(w[:,2]>.035)&(w[:,2]<.070)]
        if len(near):
            d=min(np.hypot(near[:,0]-a,near[:,1]-b).min() for a in (.174,-.174) for b in (.174,-.174)); print('clearance',k,'%.0f mm'%((d-.146)*1e3))
open(OUT,'wb').write(trimesh.exchange.gltf.export_glb(sc,include_normals=True))
