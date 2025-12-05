import os
from glob import glob
from setuptools import find_packages, setup

package_name = 'mindpilot'

setup(
    name=package_name,
    version='0.0.2',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob(os.path.join('launch', '*.py'))),
    ],
    install_requires=['setuptools', 'requests'],
    zip_safe=True,
    maintainer='MindPilot Team',
    maintainer_email='developer@mindpilot.ai',
    description='MindPilot - 小援急救四足机器人控制系统（基于树莓派和华为MindSpore）',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'pathfinding_view = mindpilot.pathfinding_view:main',
            'first_aid_guide = mindpilot.first_aid_guide:main',
            'main_panel = mindpilot.main_panel:main',
        ],
    },
)
