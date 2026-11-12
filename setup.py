"""
Setup script for CaptchaForge.

Install in editable mode::

    pip install -e .

Or build a wheel::

    python setup.py bdist_wheel
"""

from setuptools import find_packages, setup

setup(
    name="captcha-forge",
    version="1.0.0",
    description="A professional, fully-featured captcha generation library with web GUI and CLI.",
    author="CaptchaForge",
    license="GPL-3.0-or-later",
    packages=find_packages(exclude=["tests*"]),
    python_requires=">=3.10",
    install_requires=[
        "Pillow>=10.0.0",
        "numpy>=1.24.0",
        "Flask>=3.0.0",
        "Flask-CORS>=4.0.0",
        "click>=8.1.0",
        "PyYAML>=6.0",
        "colorama>=0.4.6",
        "rich>=13.0.0",
        "python-dotenv>=1.0.0",
    ],
    entry_points={
        "console_scripts": [
            "captcha-forge=captcha_forge.cli.commands:cli",
        ],
    },
    package_data={
        "captcha_forge": ["web/static/**/*", "web/static/*"],
    },
    include_package_data=True,
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: GNU General Public License v3 or later (GPLv3+)",
        "Topic :: Security",
        "Topic :: Multimedia :: Graphics",
    ],
)
