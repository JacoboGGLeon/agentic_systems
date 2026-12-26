"""Require the inherited active boundary for each pytest process."""
import os
import sitecustomize


def pytest_configure(config):
    if not sitecustomize.verify_active(os.environ['MUTATION_OFFLINE_ROOT']):
        raise RuntimeError('Mutation worker has no registered offline hook')
