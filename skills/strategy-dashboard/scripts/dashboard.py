#!/usr/bin/env python3
"""Build Strategy Library dashboards from a JSON spec over REST: profile a dataset, check a spec, build and verify.

  python3 skills/strategy-dashboard/scripts/dashboard.py profile "<dataset name or id>" -o work/ds.json
  python3 skills/strategy-dashboard/scripts/dashboard.py check skills/strategy-dashboard/examples/enterprise-hub.json
  python3 skills/strategy-dashboard/scripts/dashboard.py build my-spec.json

See skills/strategy-dashboard/SKILL.md. Sign-in is strategy_auth.py's (MSTR_AUTH_METHOD / --auth-method).
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from sdc.cli import main  # noqa: E402

if __name__ == '__main__':
    main()
