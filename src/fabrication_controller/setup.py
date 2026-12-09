from setuptools import setup


package_name = 'fabrication_controller'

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
    description='Advance a simulated fabrication cycle from stable gestures.',
    license='LicenseRef-Pending',
    entry_points={
        'console_scripts': [
            'fabrication_controller_node = fabrication_controller.fabrication_controller_node:main',
        ],
    },
)
