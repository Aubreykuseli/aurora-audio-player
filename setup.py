# -*- coding: utf-8 -*-
"""Aurora Audio Player - packaging configuration."""

from pathlib import Path
from setuptools import setup, find_packages

long_description = (Path(__file__).parent / "README.md").read_text(encoding="utf-8") \
    if (Path(__file__).parent / "README.md").exists() else ""

setup(
    name="aurora-audio-player",
    version="1.0.0",
    author="Aurora Project",
    description="Professional, production-ready audio player with enterprise features",
    long_description=long_description,
    long_description_content_type="text/markdown",
    python_requires=">=3.10",
    packages=find_packages(where="src") + find_packages(where="."),
    package_dir={"": "."},
    install_requires=[
        "python-vlc>=3.0.12122",
        "sounddevice>=0.4.6",
        "mutagen>=1.47.0",
        "PyQt6>=6.5.0",
        "SQLAlchemy>=2.0.0",
        "pydantic>=2.0.0",
        "pydantic-settings>=2.0.0",
        "requests>=2.31.0",
        "watchdog>=3.0.0",
        "numpy>=1.24.0",
        "feedparser>=6.0.10",
    ],
    extras_require={
        "dsp": ["librosa>=0.10.1", "scipy>=1.11.0", "pydub>=0.25.1"],
        "dev": ["pytest>=7.4.0", "pytest-qt>=4.2.0", "pytest-cov>=4.1.0",
                "mypy>=1.5.0", "ruff>=0.1.0", "black>=23.9.0"],
    },
    entry_points={
        "console_scripts": [
            "aurora=main:main",
        ],
        "gui_scripts": [
            "aurora-gui=main:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Environment :: X11 Applications :: Qt",
        "Intended Audience :: End Users/Desktop",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Multimedia :: Sound/Audio :: Players",
    ],
)
