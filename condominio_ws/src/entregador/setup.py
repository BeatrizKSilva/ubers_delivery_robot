from glob import glob
from setuptools import setup
p = 'entregador'
setup(name=p, version='0.1.0', packages=[p],
      data_files=[('share/ament_index/resource_index/packages', ['resource/' + p]),
                  ('share/' + p, ['package.xml']),
                  ('share/' + p + '/config', glob('config/*.yaml'))],
      install_requires=['setuptools'], zip_safe=True,
      entry_points={'console_scripts': ['entregas = entregador.entregas:main',
                                          'alerta_lidar = entregador.alerta_lidar:main',
                                          'freio = entregador.freio:main',
                                          'gravador = entregador.gravador:main',
                                          'vigia = entregador.vigia:main',
                                          'guarda_nav2 = entregador.guarda_nav2:main']})
