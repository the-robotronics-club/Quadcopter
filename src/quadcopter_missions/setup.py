from setuptools import find_packages, setup

package_name = 'quadcopter_missions'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml', 'nidar/MISSION.md']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='remandey',
    maintainer_email='reman.airport@gmail.com',
    description='Autonomous search mission, failsafes and RViz ground station',
    license='TODO: License declaration',
    entry_points={
        'console_scripts': [
            'health_monitor = quadcopter_missions.health_monitor:main',
            'health_panel = quadcopter_missions.health_panel:main',
            'mission_manager = quadcopter_missions.mission_manager:main',
            'mission_display = quadcopter_missions.mission_display:main',
        ],
    },
)
