from setuptools import setup, find_packages

with open("requirements.txt") as f:
	install_requires = f.read().strip().split("\n")

# get version from __version__ variable in iteers_mobile_money/__init__.py
from iteers_mobile_money import __version__ as version

setup(
	name="iteers_mobile_money",
	version=version,
	description="Iteers app for mpesa payments",
	author="ITEERS",
	author_email="info@iteers.co.ke",
	packages=find_packages(),
	zip_safe=False,
	include_package_data=True,
	install_requires=install_requires
)
