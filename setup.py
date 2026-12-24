from setuptools import setup

# Metadata lives in pyproject.toml (PEP 621). This shim only keeps
# setuptools_scm versioning and `pip install -e .` working.
setup(use_scm_version=True)
