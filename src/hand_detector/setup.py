from setuptools import setup


package_name = 'hand_detector'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', [f'resource/{package_name}']),
        (f'share/{package_name}', ['package.xml']),
    ],
    install_requires=['setuptools'],
    extras_require={'test': ['pytest']},
    maintainer='MRAC 02 project author',
    maintainer_email='maintainer@example.invalid',
    description='Publish hand observations for the fabrication demo.',
    license='LicenseRef-Pending',
    entry_points={
        'console_scripts': [
            'hand_detector_node = hand_detector.hand_detector_node:main',
            'synthetic_hand_publisher = hand_detector.synthetic_hand_publisher:main',
        ],
    },
)
