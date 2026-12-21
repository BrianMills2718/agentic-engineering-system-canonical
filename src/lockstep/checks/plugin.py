"""Backward-compatibility alias shim for `lockstep.checks_domain.pytest_plugin`."""

import sys as _sys

from lockstep.checks_domain import pytest_plugin as _pytest_plugin

_sys.modules[__name__] = _pytest_plugin
