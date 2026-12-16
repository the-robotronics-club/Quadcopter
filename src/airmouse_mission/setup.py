from glob import glob

from setuptools import find_packages, setup

package_name = 'airmouse_mission'

setup(
    name=package_name,
    version='1.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.py')),
        ('share/' + package_name + '/models', glob('models/*.pt')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='remandey',
    maintainer_email='reman.airport@gmail.com',
    description='Onboard autonomy for NIDAR AirMouse',
    license='TODO: License declaration',
    entry_points={
        'console_scripts': [
            'autonomy = airmouse_mission.autonomy_node:main',
            'detector = airmouse_mission.detector_node:main',
            'referee = airmouse_mission.referee_node:main',
            'recorder = airmouse_mission.recorder_node:main',
            'compose_video = airmouse_mission.compose_video:main',
            'gcs_headless = airmouse_mission.gcs_headless:main',
        ],
    },
)
