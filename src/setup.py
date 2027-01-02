from glob import glob
from os.path import dirname
from re import search

from setuptools import setup
import setup_translate

pkg = 'Extensions.EnigmaLight'
with open('EnigmaLight/__init__.py', encoding='utf-8') as f:
    version = search(r'__version__ = "([^"]+)"', f.read()).group(1)  # The version is only kept there.

# The scripts and samples for the program, they are not part of the plugin
addons = {}
for name in glob('elight-addons/**/*.*', recursive=True):
    if '__pycache__' not in name:
        addons.setdefault('/home/' + dirname(name).replace('\\', '/'), []).append(name)
addons['/home/elight-addons/config_samples'] = glob('EnigmaLight/config_samples/*')
addons['/home/elight-addons/profiles_empty'] = glob('EnigmaLight/profiles/*')

setup(name='enigma2-plugin-extensions-enigmalight',
       version=version,
       description='Ambient light behind the TV, in the colors of the picture',
       package_dir={pkg: 'EnigmaLight'},
       packages=[pkg],
       package_data={pkg: ['*.png', '*.xml', 'config_samples/*.conf', 'mvi/*.mvi', 'profiles/*.profile', 'remote/*', 'skins/**/*.*', 'locale/*/LC_MESSAGES/*.mo']},
       data_files=sorted(addons.items()),
       cmdclass=setup_translate.cmdclass,  # for translation
      )
