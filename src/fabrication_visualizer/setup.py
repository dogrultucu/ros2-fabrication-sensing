from setuptools import setup


package_name = 'fabrication_visualizer'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', [f'resource/{package_name}']),
        (f'share/{package_name}', ['package.xml']),
        (f'share/{package_name}/config', ['config/fabrication.rviz']),
        (f'share/{package_name}/launch', ['launch/fabrication_demo.launch.py']),
    ],
    install_requires=['setuptools'],
    extras_require={'test': ['pytest']},
    maintainer='MRAC 02 project author',
    maintainer_email='maintainer@example.invalid',
    description='Display the simulated ceramic fabrication cycle in RViz.',
    license='LicenseRef-Pending',
    entry_points={
        'console_scripts': [
            'fabrication_visualizer_node = '
            'fabrication_visualizer.fabrication_visualizer_node:main',
        ],
    },
)
