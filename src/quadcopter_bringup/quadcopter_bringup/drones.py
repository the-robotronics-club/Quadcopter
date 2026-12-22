"""What differs between the simulated drones, and the sensor noise they can have."""

import os

# Sensor positions are relative to base_link (x, y, z in metres, pitch in
# radians) and must match the model files. robot_radius reaches the furthest
# corner, propellers included; clearance is what the search adds to it, and must
# exceed collision_margin_distance in nav2_params.yaml or goals are unreachable.
DRONES = {
    'x500': {
        'model': 'x500_nav2',
        'lidar': (0.10, 0.0, 0.24), 'lidar_min_range': 0.35,
        'camera': (0.12, 0.0, 0.02, 0.3), 'camera_min_range': 0.6,
        'robot_radius': 0.38, 'clearance': 0.07,
        'motor_speed': (150.0, 1000.0),
        'px4': {},
    },
    'compact': {
        'model': 'compact_nav2',
        'lidar': (0.0, 0.0, 0.095), 'lidar_min_range': 0.15,
        # Tilted further down, to see people on the floor of a small room.
        'camera': (0.14, 0.0, -0.05, 0.5), 'camera_min_range': 0.8,
        'robot_radius': 0.27, 'clearance': 0.10,
        'motor_speed': (0.0, 2200.0),
        'px4': {
            'CA_ROTOR0_PX': '0.115', 'CA_ROTOR0_PY': '0.115',
            'CA_ROTOR1_PX': '-0.115', 'CA_ROTOR1_PY': '-0.115',
            'CA_ROTOR2_PX': '0.115', 'CA_ROTOR2_PY': '-0.115',
            'CA_ROTOR3_PX': '-0.115', 'CA_ROTOR3_PY': '0.115',
            'THR_MDL_FAC': '1.0', 'MPC_THR_HOVER': '0.46',
            'MPC_XY_VEL_P_ACC': '2.6',
            'MC_ROLLRATE_P': '0.11', 'MC_PITCHRATE_P': '0.11',
            'MC_ROLLRATE_I': '0.16', 'MC_PITCHRATE_I': '0.16',
            'MC_ROLLRATE_D': '0.0022', 'MC_PITCHRATE_D': '0.0022',
            'EKF2_RNG_POS_Z': '0.06', 'EKF2_MIN_RNG': '0.05',
        },
    },
}

LIDAR_NOISE = 0.012     # metres, like a small spinning lidar
CAMERA_NOISE = 0.007    # of full brightness


def add_noise(drone_sdf, camera_sdf, directory):
    """Write noisy copies of the drone and its camera; return the drone file."""
    def noise(level):
        return ('<noise><type>gaussian</type><mean>0</mean>'
                f'<stddev>{level}</stddev></noise>')

    with open(drone_sdf) as f:
        drone = f.read()
    with open(camera_sdf) as f:
        camera = f.read()
    # The lidar is the only sensor with this maximum range.
    before, after = drone.split('<max>12.0</max>')
    end = after.index('</range>') + len('</range>')
    drone = before + '<max>12.0</max>' + after[:end] + noise(LIDAR_NOISE) + after[end:]
    drone = drone.replace('model://OakD-Lite<', 'model://OakD-Lite-noisy<')
    # Only the colour camera, which comes first; depth noise is not modelled.
    camera = camera.replace('</clip>', '</clip>' + noise(CAMERA_NOISE), 1)
    folder = os.path.join(directory, 'OakD-Lite-noisy')
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 'model.sdf'), 'w') as f:
        f.write(camera)
    with open(os.path.join(folder, 'model.config'), 'w') as f:
        f.write('<?xml version="1.0"?><model><name>OakD-Lite-noisy</name>'
                '<sdf version="1.9">model.sdf</sdf></model>')
    path = os.path.join(directory, 'drone.sdf')
    with open(path, 'w') as f:
        f.write(drone)
    return path
