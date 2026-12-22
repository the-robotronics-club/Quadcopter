from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'quadcopter_bringup'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name, ['X500_SIMULATION.md']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
        ('share/' + package_name + '/config', glob('config/*')),
        ('share/' + package_name + '/models', ['models/README.md']),
        *[('share/' + package_name + '/' + folder,
           [path for path in glob(folder + '/*') if os.path.isfile(path)])
          for folder in glob('models/*') + glob('models/*/meshes') if os.path.isdir(folder)],
        ('share/' + package_name + '/worlds', glob('worlds/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='remandey',
    maintainer_email='reman.airport@gmail.com',
    description='TODO: Package description',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'teleop = quadcopter_bringup.teleop:main',
            'nav2_px4_bridge = quadcopter_bringup.nav2_px4_bridge:main',
            'maze_world = quadcopter_bringup.maze_world:main',
        ],
    },
)
