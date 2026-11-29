from setuptools import setup, find_packages

setup(
    name="loopcircuit",
    version="0.1.0",
    packages=find_packages(),
    entry_points={
        "console_scripts": [
            "loopcircuit=loopcircuit.cli:main",
        ],
    },
)
