from setuptools import find_packages, setup

package_name = 'quadcopter_localization'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='remandey',
    maintainer_email='reman.airport@gmail.com',
    description='GPS-free odometry and its PX4 external-vision bridge',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'lidar_odometry = quadcopter_localization.lidar_odometry:main',
            'external_odometry_bridge = '
            'quadcopter_localization.external_odometry_bridge:main',
        ],
    },
)
