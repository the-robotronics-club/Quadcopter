"""
Generate a NIDAR-style maze world, with survivors, for Gazebo Ignition.

The drone starts at the world origin facing +x, in the entry cell. Survivors
are three-sided photo figures, so a real person detector has something to detect
from every direction.
"""

import argparse
import json
import math
import os
import random

WALL_HEIGHT = 2.5
WALL_THICKNESS = 0.1

WORLD = """<?xml version="1.0"?>
<sdf version="1.9">
  <world name="{world}">
    <physics name="4ms" type="ignored">
      <max_step_size>0.004</max_step_size>
      <real_time_factor>1.0</real_time_factor>
    </physics>
    <plugin filename="ignition-gazebo-physics-system"
            name="ignition::gazebo::systems::Physics"/>
    <plugin filename="ignition-gazebo-user-commands-system"
            name="ignition::gazebo::systems::UserCommands"/>
    <plugin filename="ignition-gazebo-scene-broadcaster-system"
            name="ignition::gazebo::systems::SceneBroadcaster"/>
    <plugin filename="ignition-gazebo-contact-system"
            name="ignition::gazebo::systems::Contact"/>
    <plugin filename="ignition-gazebo-imu-system"
            name="ignition::gazebo::systems::Imu"/>
    <plugin filename="ignition-gazebo-air-pressure-system"
            name="ignition::gazebo::systems::AirPressure"/>
    <plugin filename="ignition-gazebo-magnetometer-system"
            name="ignition::gazebo::systems::Magnetometer"/>
    <plugin filename="ignition-gazebo-navsat-system"
            name="ignition::gazebo::systems::NavSat"/>
    <plugin filename="ignition-gazebo-sensors-system"
            name="ignition::gazebo::systems::Sensors">
      <render_engine>ogre2</render_engine>
    </plugin>
    <gravity>0 0 -9.8</gravity>
    <magnetic_field>6e-06 2.3e-05 -4.2e-05</magnetic_field>
    <atmosphere type="adiabatic"/>
    <spherical_coordinates>
      <surface_model>EARTH_WGS84</surface_model>
      <world_frame_orientation>ENU</world_frame_orientation>
      <latitude_deg>47.397971</latitude_deg>
      <longitude_deg>8.546163</longitude_deg>
      <elevation>0</elevation>
    </spherical_coordinates>
    <scene><ambient>0.7 0.7 0.7 1</ambient><background>0.7 0.7 0.7 1</background></scene>
    <light name="sun" type="directional">
      <pose>0 0 10 0 0 0</pose>
      <cast_shadows>false</cast_shadows>
      <direction>-0.4 0.3 -0.9</direction>
      <diffuse>0.8 0.8 0.8 1</diffuse>
      <specular>0.1 0.1 0.1 1</specular>
    </light>
    <model name="ground_plane">
      <static>true</static>
      <link name="link">
        <collision name="collision">
          <geometry><plane><normal>0 0 1</normal><size>100 100</size></plane></geometry>
        </collision>
        <visual name="visual">
          <geometry><plane><normal>0 0 1</normal><size>100 100</size></plane></geometry>
          <material>
            <ambient>0.5 0.5 0.5 1</ambient><diffuse>0.5 0.5 0.5 1</diffuse>
          </material>
        </visual>
      </link>
    </model>
    <model name="maze">
      <static>true</static>
      <link name="link">
{walls}
      </link>
    </model>
{survivors}
  </world>
</sdf>
"""

BOX = """        <{kind} name="{name}">
          <pose>{x:.3f} {y:.3f} {z:.3f} 0 0 0</pose>
          <geometry><box><size>{sx:.3f} {sy:.3f} {sz:.3f}</size></box></geometry>{material}
        </{kind}>"""

WALL_MATERIAL = """
          <material>
            <ambient>0.75 0.7 0.6 1</ambient><diffuse>0.75 0.7 0.6 1</diffuse>
          </material>"""

SURVIVOR = """    <model name="survivor_{i}">
      <static>true</static>
      <pose>{x:.3f} {y:.3f} {z:.3f} 0 0 {yaw:.4f}</pose>
      <link name="link">
{sides}
      </link>
    </model>"""

SURVIVOR_SIDE = """        <visual name="side_{side}">
          <pose>{dx:.4f} {dy:.4f} 0 0 0 {turn:.4f}</pose>
          <geometry><box><size>{width:.3f} 0.01 {height:.3f}</size></box></geometry>
          <material>
            <ambient>1 1 1 1</ambient><diffuse>1 1 1 1</diffuse>
            <pbr><metal><albedo_map>{image}</albedo_map>
              <metalness>0.0</metalness><roughness>1.0</roughness></metal></pbr>
          </material>
        </visual>"""

NEIGHBOURS = {'N': (0, 1), 'S': (0, -1), 'E': (1, 0), 'W': (-1, 0)}


def carve(columns, rows, seed, loops):
    """Return the set of open cell-to-cell edges of a random maze."""
    rng = random.Random(seed)
    start = (0, rows // 2)
    seen, stack, edges = {start}, [start], set()
    while stack:
        c, r = stack[-1]
        options = [(c + dc, r + dr) for dc, dr in NEIGHBOURS.values()
                   if 0 <= c + dc < columns and 0 <= r + dr < rows
                   and (c + dc, r + dr) not in seen]
        if not options:
            stack.pop()
            continue
        nxt = rng.choice(options)
        edges.add(frozenset([(c, r), nxt]))
        seen.add(nxt)
        stack.append(nxt)
    closed = [frozenset([(c, r), (c + dc, r + dr)])
              for c in range(columns) for r in range(rows)
              for dc, dr in ((1, 0), (0, 1))
              if c + dc < columns and r + dr < rows
              and frozenset([(c, r), (c + dc, r + dr)]) not in edges]
    edges.update(rng.sample(closed, min(loops, len(closed))))
    return edges


def person_image(directory):
    """Crop one pedestrian out of the sample photo that ships with Ultralytics."""
    try:
        import cv2
        from ultralytics.utils import ASSETS
        photo = cv2.imread(str(ASSETS / 'bus.jpg'))
        crop = photo[385:910, 45:250]
    except (ImportError, TypeError):
        return None
    path = os.path.join(directory, 'survivor.png')
    cv2.imwrite(path, crop)
    return path, crop.shape[1] / crop.shape[0]


def generate(directory, columns=5, rows=4, cell=2.0, seed=3, loops=2, survivors=4,
             world='nidar_maze'):
    """Write the world; return (path, metadata) with ground truth for checking."""
    os.makedirs(directory, exist_ok=True)
    edges = carve(columns, rows, seed, loops)
    entry = (0, rows // 2)

    def centre(c, r):
        return (c - entry[0]) * cell, (r - entry[1]) * cell

    walls = []

    def wall(x, y, along_x):
        length = cell + WALL_THICKNESS
        size = (length, WALL_THICKNESS) if along_x else (WALL_THICKNESS, length)
        for kind, material in (('collision', ''), ('visual', WALL_MATERIAL)):
            walls.append(BOX.format(
                kind=kind, name=f'{kind}_{len(walls)}', x=x, y=y, z=WALL_HEIGHT / 2,
                sx=size[0], sy=size[1], sz=WALL_HEIGHT, material=material))

    for c in range(columns):
        for r in range(rows):
            x, y = centre(c, r)
            if c + 1 == columns or frozenset([(c, r), (c + 1, r)]) not in edges:
                wall(x + cell / 2, y, along_x=False)
            if r + 1 == rows or frozenset([(c, r), (c, r + 1)]) not in edges:
                wall(x, y + cell / 2, along_x=True)
            if r == 0:
                wall(x, y - cell / 2, along_x=True)
            if c == 0 and (c, r) != entry:      # the entry cell stays open
                wall(x - cell / 2, y, along_x=False)

    rng = random.Random(seed + 1000)
    cells = [(c, r) for c in range(columns) for r in range(rows)
             if abs(c - entry[0]) + abs(r - entry[1]) > 1]
    image = person_image(directory) if survivors else None
    placed, blocks = [], []
    for i, (c, r) in enumerate(rng.sample(cells, min(survivors, len(cells))) if image else []):
        # Stand the figure next to a closed wall of the cell.
        sides = [s for s, (dc, dr) in NEIGHBOURS.items()
                 if frozenset([(c, r), (c + dc, r + dr)]) not in edges]
        dc, dr = NEIGHBOURS[rng.choice(sides)] if sides else (0, 0)
        x, y = centre(c, r)
        x += dc * (cell / 2 - 0.45)
        y += dr * (cell / 2 - 0.45)
        height = 1.5
        width = height * image[1]
        sides = []
        for side in range(3):
            turn = side * 2 * math.pi / 3
            inset = width / (2 * math.sqrt(3))
            sides.append(SURVIVOR_SIDE.format(
                side=side, dx=inset * math.sin(turn), dy=-inset * math.cos(turn), turn=turn,
                width=width, height=height, image=image[0]))
        blocks.append(SURVIVOR.format(i=i, x=x, y=y, z=height / 2 + 0.02,
                                      yaw=rng.uniform(0, 2 * math.pi),
                                      sides='\n'.join(sides)))
        placed.append([round(x, 3), round(y, 3)])

    path = os.path.join(directory, f'{world}.sdf')
    with open(path, 'w') as f:
        f.write(WORLD.format(world=world, walls='\n'.join(walls), survivors='\n'.join(blocks)))
    meta = {
        'world': world,
        'survivors': placed,
        # Arena rectangle in the start frame (x forward, y left), metres.
        'arena': [-cell / 2, (columns - 0.5) * cell,
                  -(entry[1] + 0.5) * cell, (rows - entry[1] - 0.5) * cell],
        'cell': cell,
    }
    with open(os.path.join(directory, f'{world}.json'), 'w') as f:
        json.dump(meta, f, indent=2)
    return path, meta


def main():
    """Command line entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', default='.', help='output directory')
    parser.add_argument('--columns', type=int, default=5)
    parser.add_argument('--rows', type=int, default=4)
    parser.add_argument('--cell', type=float, default=2.0, help='cell size (m)')
    parser.add_argument('--seed', type=int, default=3)
    parser.add_argument('--loops', type=int, default=2, help='extra openings')
    parser.add_argument('--survivors', type=int, default=4)
    args = parser.parse_args()
    path, meta = generate(os.path.abspath(args.out), args.columns, args.rows, args.cell,
                          args.seed, args.loops, args.survivors)
    print(path)
    print(json.dumps(meta, indent=2))


if __name__ == '__main__':
    main()
