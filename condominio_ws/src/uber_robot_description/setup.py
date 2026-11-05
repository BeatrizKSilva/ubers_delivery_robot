from glob import glob
from setuptools import setup
p = 'uber_robot_description'
setup(
    name=p, version='0.1.0', packages=[],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + p]),
        ('share/' + p, ['package.xml']),
        ('share/' + p + '/meshes', glob('meshes/*')),
        ('share/' + p + '/urdf', glob('urdf/*')),
        ('share/' + p + '/launch', glob('launch/*.py')),
        ('share/' + p + '/worlds', glob('worlds/*')),
        ('lib/' + p, glob('scripts/*.py')),          # scripts executaveis (ros2 run)
    ],
    install_requires=['setuptools'], zip_safe=True,
)
