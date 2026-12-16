"""Jetson + sensor payload, metres, base_link frame (x fwd, y left, z up)."""
import numpy as np, trimesh
from shapely.geometry import box as sbox, Point, Polygon
from shapely.ops import unary_union
from trimesh.transformations import euler_matrix, translation_matrix as T
from trimesh.visual.material import PBRMaterial
from trimesh.visual import TextureVisuals
MATS={ # rgb, metallic, roughness
 'Deck':((.035,.037,.04),.2,.45),'Standoff':((1,.36,.03),.6,.35),'PCB':((.008,.07,.026),.1,.5),
 'Heatsink':((.03,.032,.035),.5,.42),'Fan':((.012,.012,.013),0,.55),'Port':((.55,.56,.58),.95,.3),
 'PortDark':((.01,.01,.012),0,.6),'Gold':((.75,.5,.12),1,.3),'Alu':((.5,.51,.53),.9,.32),
 'Glass':((.008,.009,.012),.1,.08),'Lens':((.02,.03,.07),.3,.05),'GpsShell':((.03,.032,.035),0,.45),
 'GpsMark':((1,.36,.03),0,.5),'Lw20':((.04,.042,.045),.2,.5)}
class Part:
    def __init__(s): s.m={}
    def add(s,mat,mesh,M=None):
        if M is not None: mesh=mesh.copy(); mesh.apply_transform(M)
        s.m.setdefault(mat,[]).append(mesh); return s
    def box(s,mat,x0,x1,y0,y1,z0,z1): return s.add(mat,trimesh.creation.box(bounds=[[x0,y0,z0],[x1,y1,z1]]))
    def cyl(s,mat,r,p0,p1,n=32): return s.add(mat,trimesh.creation.cylinder(radius=r,segment=[p0,p1],sections=n))
    def ext(s,mat,poly,z0,z1,M=None):
        e=trimesh.creation.extrude_polygon(poly,z1-z0); e.apply_translation([0,0,z0]); return s.add(mat,e,M)
    def meshes(s):
        for k,l in s.m.items():
            me=trimesh.util.concatenate(l); me.merge_vertices(); me=trimesh.graph.smooth_shade(me,angle=np.radians(35)); _=me.vertex_normals
            rgb,m,r=MATS[k]; me.visual=TextureVisuals(material=PBRMaterial(name=k,baseColorFactor=[int(255*c) for c in rgb]+[255],metallicFactor=m,roughnessFactor=r)); yield k,me
def rr(x0,x1,y0,y1,r): return sbox(x0+r,y0+r,x1-r,y1-r).buffer(r,quad_segs=8)
DECK=.082            # deck underside height; top plate is at .025, Pixhawk top at .051
def deck():
    p=Part(); t=.002
    o=Polygon([(-.092,-.028),(-.075,-.045),(.075,-.045),(.092,-.028),(.092,.028),(.075,.045),(-.075,.045),(-.092,.028)]).buffer(-.003).buffer(.003)
    holes=[rr(x-.004,x+.004,s*.030-.006,s*.030+.006,.0035) for x in (-.083,.086) for s in (-.3,.3)]
    p.ext('Deck',o.difference(unary_union(holes)),DECK,DECK+t)
    for x in (-.058,.058):
        for y in (-.038,.038):
            p.cyl('Standoff',.003,[x,y,.025],[x,y,DECK],6); p.cyl('Port',.0027,[x,y,DECK+t],[x,y,DECK+t+.0018],20)
    return p
def jetson():        # Orin Nano dev kit: 100 x 79 mm carrier, I/O on one long edge (-y)
    p=Part(); ox,oy,z=-.036,0,DECK+.002
    X=lambda a:ox+a; Y=lambda a:oy+a
    for a in (-.046,.046):
        for b in (-.0355,.0355): p.cyl('Port',.0022,[X(a),Y(b),z],[X(a),Y(b),z+.005],16)
    b=z+.005; p.ext('PCB',rr(X(-.05),X(.05),Y(-.0395),Y(.0395),.002),b,b+.0016); b+=.0016
    e=Y(-.0405)                                             # port face, 1 mm proud
    def port(x0,x1,h,d,slots,mat='Port'):
        p.box(mat,X(x0),X(x1),e,e+d,b,b+h)
        for (u0,u1,v0,v1) in slots: p.box('PortDark',X(u0),X(u1),e-.0003,e+.001,b+v0,b+v1)
    port(-.047,-.038,.011,.013,[(-.0455,-.0395,.003,.009)],'PortDark')          # DC jack
    port(-.035,-.017,.0065,.015,[(-.0335,-.0185,.0015,.005)])                   # DisplayPort
    for c in (-.0065,.0085): port(c-.0066,c+.0066,.0155,.0165,[(c-.0055,c+.0055,.0015,.0065),(c-.0055,c+.0055,.009,.014)]) # USB-A x4
    port(.0175,.0335,.0135,.018,[(.0195,.0315,.002,.0105)])                     # RJ45
    port(.037,.046,.0033,.008,[(.0378,.0452,.0008,.0025)])                      # USB-C
    p.box('PortDark',X(-.0255),X(.0255),Y(.033),Y(.038),b,b+.0025)              # 40-pin header
    for i in range(20):
        for k in (0,1):
            x=X(-.02413+i*.00254); y=Y(.0342+k*.00254); p.box('Gold',x-.0003,x+.0003,y-.0003,y+.0003,b+.0025,b+.0085)
    p.box('PCB',X(-.035),X(.035),Y(-.022),Y(.023),b+.005,b+.0062)               # Orin Nano module
    p.box('PortDark',X(-.034),X(.034),Y(.021),Y(.027),b,b+.006)                 # SO-DIMM socket
    h=b+.0062; x0,x1,y0,y1=-.033,.033,-.0225,.0265
    p.box('Heatsink',X(x0),X(x1),Y(y0),Y(y1),h,h+.004)
    n=23; top=h+.0185
    c=(X(0),Y(.002)); R=.0195
    for i in range(n):                                       # fins, cut away around the fan
        x=X(x0+.0006+i*(x1-x0-.0012)/(n-1)); dx=abs(x-c[0])
        segs=[(Y(y0),Y(y1))]
        if dx<R+.0008:
            g=np.sqrt((R+.0008)**2-dx**2); segs=[(Y(y0),c[1]-g),(c[1]+g,Y(y1))]
        for s0,s1 in segs:
            if s1-s0>.0005: p.box('Heatsink',x-.0005,x+.0005,s0,s1,h+.004,top)
    ring=Point(c).buffer(R,quad_segs=16); p.ext('Fan',ring.difference(Point(c).buffer(R-.0012,quad_segs=16)),h+.004,top+.0008)
    p.ext('Fan',Point(c).buffer(.0085,quad_segs=12),h+.005,top)
    for k in range(9):                                       # fan blades
        bl=trimesh.creation.box(extents=[.0102,.0075,.0007]); p.add('Fan',bl,T([c[0],c[1],top-.004])@euler_matrix(0,0,k*2*np.pi/9)@T([.0133,0,0])@euler_matrix(.55,0,0))
    return p
def realsense():     # D435i: 90 x 25 x 25 mm
    p=Part(); c=np.array([.126,0,.0225]); L=.090; H=.025; D=.025
    F=T(c)@np.array([[0,0,1,0],[1,0,0,0],[0,1,0,0],[0,0,0,1.]])   # extrude axis -> +x, u -> y, v -> z
    st=lambda l,h:sbox(-(l-h)/2,-h/2,(l-h)/2,h/2).union(Point(-(l-h)/2,0).buffer(h/2,quad_segs=12)).union(Point((l-h)/2,0).buffer(h/2,quad_segs=12))
    p.ext('Alu',st(L-.003,H-.003),-D/2,-D/2+.0015,F); p.ext('Alu',st(L,H),-D/2+.0015,D/2-.001,F)
    p.ext('Glass',st(L-.003,H-.003),D/2-.001,D/2+.0002,F)
    for y,r,m in ((.0175,.0042,'Lens'),(.0035,.0033,'Lens'),(-.0325,.0042,'Lens'),(.0325,.0036,'Lens')): # left IR, projector, right IR, RGB
        p.ext('PortDark',Point(y,0).buffer(r+.0016,quad_segs=10).difference(Point(y,0).buffer(r,quad_segs=10)),D/2,D/2+.0007,F)
        s=trimesh.creation.icosphere(subdivisions=2,radius=r); s.apply_scale([1,1,.25]); p.add(m,s,F@T([y,0,D/2+.0002]))
    for i in range(7): p.box('PortDark',c[0]-.009+i*.0024,c[0]-.008+i*.0024,-.028,.028,c[2]+H/2-.0004,c[2]+H/2+.0002)
    p.cyl('Standoff',.005,[c[0],0,.0006],[c[0],0,c[2]-H/2+.001],24); p.box('Deck',c[0]-.011,c[0]+.011,-.016,.016,.0006,.003)
    return p
def imx219():        # 25 x 24 mm board, tilted 35 deg down below the front rails
    p=Part(); M=T([.146,0,-.041])@euler_matrix(0,np.radians(35),0)
    q=Part(); q.box('PCB',-.0005,.0005,-.0125,.0125,-.012,.012); q.box('PortDark',.0005,.0045,-.00425,.00425,-.00425,.00425)
    q.cyl('PortDark',.0036,[.0045,0,0],[.0062,0,0],24); s=trimesh.creation.icosphere(subdivisions=2,radius=.0022); s.apply_scale([.4,1,1]); s.apply_translation([.0062,0,0]); q.add('Lens',s)
    q.box('Deck',-.003,-.0005,-.0145,.0145,-.0135,.0135)
    for y in (-.0105,.0105):
        for z in (-.0095,.003): q.cyl('Gold',.0013,[.0005,y,z],[.0011,y,z],12)
    for k,l in q.m.items():
        for m in l: p.add(k,m,M)
    for y in (-.0125,.0125): p.box('Deck',.1335,.1425,y-.0015,y+.0015,-.040,-.0014)   # hanger from the front plate
    return p
def gps():           # Holybro M10 puck on a rear mast
    p=Part(); x=-.099; z=.176
    p.box('Deck',-.104,-.084,-.009,.009,DECK-.003,DECK); p.cyl('Deck',.007,[x,0,DECK-.003],[x,0,DECK+.008],28)
    p.cyl('Deck',.003,[x,0,DECK],[x,0,z],20); p.cyl('Deck',.016,[x,0,z-.002],[x,0,z],36)
    prof=np.array([[0,0],[.0235,0],[.025,.0015],[.025,.0095],[.0235,.0125],[.020,.0142],[0,.0146]])
    r=trimesh.creation.revolve(prof,sections=56); r.apply_translation([x,0,z]); p.add('GpsShell',r)
    p.ext('GpsMark',Polygon([(x+.011,0),(x-.007,.008),(x-.003,0),(x-.007,-.008)]),z+.0144,z+.0150)   # heading arrow
    return p
PARTS={'payload_deck':deck,'jetson_orin_nano':jetson,'realsense_d435i':realsense,'imx219_camera':imx219,'gps_m10':gps}
LIDAR_POSE=T([.053,0,DECK+.002])                              # PX4 lidar_2d_v2 mesh
LW20_POSE=T([-.060,0,-.0776])@euler_matrix(0,np.pi/2,0)       # PX4 LW20 mesh, pointing down
