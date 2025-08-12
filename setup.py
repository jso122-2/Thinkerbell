#!/usr/bin/env python3
"""
Setup script for Thinkerbell Unified Dataset Generator

This package provides a comprehensive pipeline for generating high-quality
synthetic influencer agreement datasets with style influence, semantic
validation, and business rule compliance.
"""

from setuptools import setup, find_packages
from pathlib import Path

# Read the README file
this_directory = Path(__file__).parent
long_description = (this_directory / "README.md").read_text(encoding='utf-8') if (this_directory / "README.md").exists() else ""

# Read requirements
def read_requirements(filename):
    """Read requirements from file."""
    requirements_path = this_directory / filename
    if requirements_path.exists():
        with open(requirements_path, 'r', encoding='utf-8') as f:
            return [line.strip() for line in f if line.strip() and not line.startswith('#')]
    return []

# Base requirements
install_requires = read_requirements('requirements-minimal.txt')

# Optional requirement sets
extras_require = {
    'full': read_requirements('requirements.txt'),
    'offline': read_requirements('requirements-offline.txt'),
    'dev': [
        'pytest>=7.0.0',
        'black>=22.0.0',
        'flake8>=5.0.0',
        'jupyter>=1.0.0',
        'ipykernel>=6.15.0',
    ],
    'ml': [
        'torch>=1.11.0',
        'transformers>=4.20.0',
        'sentence-transformers>=2.2.0',
        'faiss-cpu>=1.7.0',
    ],
    'viz': [
        'matplotlib>=3.5.0',
        'seaborn>=0.11.0',
        'wordcloud>=1.9.0',
    ]
}

setup(
    name="thinkerbell-dataset-generator",
    version="1.0.0",
    author="DAWN System",
    author_email="",
    description="Unified Style-Influenced Synthetic Dataset Generator for Training Sentence Encoders",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/your-org/thinkerbell",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Intended Audience :: Science/Research",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "Topic :: Text Processing :: Linguistic",
        "Topic :: Software Development :: Libraries :: Python Modules",
    ],
    python_requires=">=3.8",
    install_requires=install_requires,
    extras_require=extras_require,
    entry_points={
        'console_scripts': [
            'thinkerbell-generate=dataset_orchestrator:main',
            'tb-generate=dataset_orchestrator:main',
        ],
    },
    include_package_data=True,
    package_data={
        'tb_dataset': [
            'data/*',
            'config/*',
            'normalized_docs/*',
        ],
    },
    zip_safe=False,
    project_urls={
        "Bug Tracker": "https://github.com/your-org/thinkerbell/issues",
        "Documentation": "https://github.com/your-org/thinkerbell/wiki",
        "Source Code": "https://github.com/your-org/thinkerbell",
    },
) 