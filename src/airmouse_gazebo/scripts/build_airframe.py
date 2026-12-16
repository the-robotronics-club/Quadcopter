#!/usr/bin/env python3
"""Generate the AirMouse airframe model (SDF + duct mesh).

A custom 325 mm-diagonal ducted quad.  Outer size 0.406 m x 0.406 m including
propeller guards, so it fits the 2 ft x 2 ft (0.61 m) launch area and leaves
about 0.28 m each side in a 1 m corridor.  All-up mass 1.6 kg (limit 10 kg).

Usage: build_airframe.py [output_model_dir]
"""
import math
import os
import sys

ARM = 0.115            # rotor x/y offset [m]
PROP_R = 0.0762        # 6 inch propeller
DUCT_IN, DUCT_OUT, DUCT_H, DUCT_Z = 0.080, 0.088, 0.045, 0.030
MASS = 1.6
IXX, IYY, IZZ = 0.0110, 0.0110, 0.0185
GROUND = -0.110        # lowest point of the landing skids
LIDAR_Z = 0.095
CAM = (0.150, 0.0, -0.045, math.radians(20))   # x y z pitch-down
ROTORS = [             # PX4 order: FR, BL, FL, BR   (body FLU)
    (ARM, -ARM, 'ccw'), (-ARM, ARM, 'ccw'),
    (ARM, ARM, 'cw'), (-ARM, -ARM, 'cw')]


def duct_stl(path, n=48):
    """Annular duct as an ASCII STL, centred on its own axis."""
    ring = []
    for k in range(n + 1):
        a = 2 * math.pi * k / n
        c, s = math.cos(a), math.sin(a)
        h = DUCT_H / 2
        ring.append([(DUCT_IN * c, DUCT_IN * s, -h), (DUCT_OUT * c, DUCT_OUT * s, -h),
                     (DUCT_OUT * c, DUCT_OUT * s, h), (DUCT_IN * c, DUCT_IN * s, h)])
    with open(path, 'w') as f:
        f.write('solid duct\n')
        for k in range(n):
            for j in range(4):
                a, b = ring[k][j], ring[k + 1][j]
                d, c = ring[k][(j + 1) % 4], ring[k + 1][(j + 1) % 4]
                for tri in ((a, b, c), (a, c, d)):
                    u = [tri[1][i] - tri[0][i] for i in range(3)]
                    v = [tri[2][i] - tri[0][i] for i in range(3)]
                    m = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
                    q = math.sqrt(sum(x * x for x in m)) or 1
                    f.write(' facet normal %.4f %.4f %.4f\n  outer loop\n' % tuple(-x / q for x in m))
                    for p in (tri[0], tri[2], tri[1]):
                        f.write('   vertex %.5f %.5f %.5f\n' % p)
                    f.write('  endloop\n endfacet\n')
        f.write('endsolid duct\n')


def mat(r, g, b, spec=0.3, emissive=0.0):
    e = f'<emissive>{r*emissive} {g*emissive} {b*emissive} 1</emissive>' if emissive else ''
    return (f'<material><ambient>{r} {g} {b} 1</ambient><diffuse>{r} {g} {b} 1</diffuse>'
            f'<specular>{spec} {spec} {spec} 1</specular>{e}</material>')


CARBON, ORANGE, GREY = mat(.05, .05, .06, .5), mat(.95, .38, .05), mat(.25, .26, .28)
BLUE, GREEN = mat(.08, .2, .55), mat(.05, .35, .15)


def visual(name, pose, geom, material):
    return (f'<visual name="{name}"><pose>{pose}</pose><geometry>{geom}</geometry>'
            f'{material}</visual>')


def box(x, y, z):
    return f'<box><size>{x} {y} {z}</size></box>'


def cyl(r, h):
    return f'<cylinder><radius>{r}</radius><length>{h}</length></cylinder>'


def build(out):
    os.makedirs(os.path.join(out, 'meshes'), exist_ok=True)
    duct_stl(os.path.join(out, 'meshes', 'duct.stl'))
    v, c, rotors, rotor_cfg = [], [], [], []
    v.append(visual('plate_bottom', '0 0 -0.012 0 0 0', box(.16, .085, .003), CARBON))
    v.append(visual('plate_top', '0 0 0.028 0 0 0', box(.15, .080, .003), CARBON))
    v.append(visual('battery', '-0.005 0 -0.034 0 0 0', box(.130, .045, .038), BLUE))
    v.append(visual('companion', '-0.01 0 0.041 0 0 0', box(.100, .075, .022), GREEN))
    v.append(visual('autopilot', '0 0 0.004 0 0 0', box(.05, .05, .022), GREY))
    v.append(visual('camera_body', f'{CAM[0]-.014} 0 {CAM[2]} 0 {CAM[3]} 0', box(.024, .09, .025), GREY))
    v.append(visual('camera_mount', '0.105 0 -0.028 0 0.3 0', box(.07, .03, .004), CARBON))
    v.append(visual('lidar_mast', '0 0 0.063 0 0 0', cyl(.022, .022), CARBON))
    v.append(visual('lidar_body', f'0 0 {LIDAR_Z-.008} 0 0 0', cyl(.035, .026), mat(.1, .1, .12, .9)))
    v.append(visual('led', '-0.075 0 0.03 0 0 0', box(.01, .05, .008), mat(1, .1, .05, .2, 1.0)))
    for i, sy in enumerate((1, -1)):
        v.append(visual(f'skid_{i}', f'0 {sy*.085} {GROUND+.006} 0 1.5708 0', cyl(.006, .20), ORANGE))
        for k, sx in enumerate((1, -1)):
            v.append(visual(f'leg_{i}{k}', f'{sx*.06} {sy*.066} -0.060 {sy*0.38} 0 0',
                            cyl(.005, .100), CARBON))
    for i, (x, y, d) in enumerate(ROTORS):
        ang = math.atan2(y, x)
        v.append(visual(f'arm_{i}', f'{x/2} {y/2} 0.005 0 0 {ang}', box(.165, .018, .010), CARBON))
        v.append(visual(f'motor_{i}', f'{x} {y} 0.016 0 0 0', cyl(.014, .022), GREY))
        colour = ORANGE if x > 0 else CARBON
        v.append(visual(f'duct_{i}', f'{x} {y} {DUCT_Z} 0 0 0',
                        '<mesh><uri>model://airmouse/meshes/duct.stl</uri></mesh>', colour))
        for k in range(3):
            a = k * math.pi / 3 + .3
            v.append(visual(f'guard_{i}{k}', f'{x} {y} {DUCT_Z+DUCT_H/2} 0 0 {a}',
                            box(2 * DUCT_IN, .003, .002), CARBON))
            v.append(visual(f'guardb_{i}{k}', f'{x} {y} {DUCT_Z-DUCT_H/2} 0 0 {a}',
                            box(2 * DUCT_IN, .003, .002), CARBON))
        c.append(f'<collision name="duct_{i}"><pose>{x} {y} {DUCT_Z} 0 0 0</pose>'
                 f'<geometry>{cyl(DUCT_OUT, DUCT_H)}</geometry></collision>')
        rotors.append(f'''
    <link name="rotor_{i}">
      <pose>{x} {y} 0.034 0 0 0</pose>
      <inertial><mass>0.005</mass><inertia><ixx>3e-6</ixx><iyy>3e-6</iyy><izz>6e-6</izz></inertia></inertial>
      {visual('blade', '0 0 0 0.12 0 0', box(2*PROP_R, .016, .002), mat(.7, .7, .72))}
      {visual('blade2', '0 0 0 0 0.12 0', box(.016, 2*PROP_R, .002), mat(.7, .7, .72))}
    </link>
    <joint name="rotor_{i}_joint" type="revolute">
      <parent>base_link</parent><child>rotor_{i}</child>
      <axis><xyz>0 0 1</xyz><limit><lower>-1e16</lower><upper>1e16</upper></limit></axis>
    </joint>''')
        rotor_cfg.append(f'<rotor><joint>rotor_{i}_joint</joint><position>{x} {y} 0.034</position>'
                         f'<direction>{d}</direction></rotor>')
    c.append(f'<collision name="body"><pose>0 0 0.02 0 0 0</pose><geometry>{box(.17, .09, .17)}</geometry></collision>')
    c.append(f'<collision name="skids"><pose>0 0 {GROUND+.005} 0 0 0</pose><geometry>{box(.20, .182, .010)}</geometry></collision>')
    names = [f'duct_{i}' for i in range(4)] + ['body', 'skids']
    contact = ''.join(f'<collision>{n}</collision>' for n in names)
    sdf = f'''<?xml version="1.0"?>
<!-- Generated by scripts/build_airframe.py: edit that file, not this one. -->
<sdf version="1.9">
  <model name="airmouse">
    <link name="base_link">
      <inertial>
        <mass>{MASS - 0.02}</mass>
        <inertia><ixx>{IXX}</ixx><iyy>{IYY}</iyy><izz>{IZZ}</izz></inertia>
      </inertial>
      {"".join(v)}
      {"".join(c)}
      <sensor name="contact" type="contact">
        <update_rate>50</update_rate>
        <contact>{contact}<topic>/airmouse/contacts</topic></contact>
      </sensor>
      <!-- 360 deg 2D lidar (LD19 / RPLIDAR class) -->
      <sensor name="lidar" type="gpu_lidar">
        <pose>0 0 {LIDAR_Z} 0 0 0</pose>
        <topic>/airmouse/scan</topic>
        <update_rate>10</update_rate>
        <ignition_frame_id>lidar</ignition_frame_id>
        <lidar>
          <scan><horizontal><samples>720</samples><resolution>1</resolution>
            <min_angle>-3.14159265</min_angle><max_angle>3.13286</max_angle></horizontal></scan>
          <range><min>0.08</min><max>12.0</max><resolution>0.01</resolution></range>
          <noise><type>gaussian</type><mean>0</mean><stddev>0.012</stddev></noise>
        </lidar>
      </sensor>
      <!-- Downward time-of-flight rangefinder (a 9 x 9 beam: Fortress crashes on tiny gpu_lidars) -->
      <sensor name="range_down" type="gpu_lidar">
        <pose>-0.09 0 -0.05 0 1.5707963 0</pose>
        <topic>/airmouse/range_down</topic>
        <update_rate>30</update_rate>
        <lidar>
          <scan><horizontal><samples>9</samples><resolution>1</resolution>
            <min_angle>-0.02</min_angle><max_angle>0.02</max_angle></horizontal>
            <vertical><samples>9</samples><min_angle>-0.02</min_angle><max_angle>0.02</max_angle></vertical></scan>
          <range><min>0.02</min><max>8.0</max><resolution>0.001</resolution></range>
          <noise><type>gaussian</type><mean>0</mean><stddev>0.006</stddev></noise>
        </lidar>
      </sensor>
      <!-- Forward RGB-D camera, tilted 20 deg down (RealSense D435 class) -->
      <sensor name="rgbd" type="rgbd_camera">
        <pose>{CAM[0]} {CAM[1]} {CAM[2]} 0 {CAM[3]:.5f} 0</pose>
        <topic>/airmouse/camera</topic>
        <update_rate>10</update_rate>
        <camera>
          <horizontal_fov>1.518</horizontal_fov>
          <image><width>640</width><height>480</height><format>R8G8B8</format></image>
          <clip><near>0.05</near><far>12</far></clip>
          <noise><type>gaussian</type><mean>0</mean><stddev>0.007</stddev></noise>
        </camera>
      </sensor>
    </link>{"".join(rotors)}

    <plugin filename="libPx4LockstepBridge.so" name="airmouse::Px4LockstepBridge">
      <port>4560</port>
      <link>base_link</link>
      <range_topic>/airmouse/range_down</range_topic>
      <max_rotor_speed>2200</max_rotor_speed>
      <max_rotor_thrust>8.5</max_rotor_thrust>
      <moment_constant>0.016</moment_constant>
      {"".join(rotor_cfg)}
    </plugin>
    <!-- Ground truth: consumed only by the referee and the video recorder. -->
    <plugin filename="ignition-gazebo-odometry-publisher-system"
            name="ignition::gazebo::systems::OdometryPublisher">
      <odom_frame>arena</odom_frame>
      <robot_base_frame>base_link</robot_base_frame>
      <odom_topic>/referee/ground_truth</odom_topic>
      <odom_publish_frequency>25</odom_publish_frequency>
      <dimensions>3</dimensions>
    </plugin>
  </model>
</sdf>
'''
    with open(os.path.join(out, 'model.sdf'), 'w') as f:
        f.write(sdf)
    with open(os.path.join(out, 'model.config'), 'w') as f:
        f.write('<?xml version="1.0"?>\n<model>\n  <name>airmouse</name>\n  <version>1.0</version>\n'
                '  <sdf version="1.9">model.sdf</sdf>\n'
                '  <description>NIDAR AirMouse ducted indoor quadrotor</description>\n</model>\n')


if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, '..', 'models', 'airmouse'))
