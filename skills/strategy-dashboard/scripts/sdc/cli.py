"""Command line: python3 skills/strategy-dashboard/scripts/dashboard.py <command>

  whoami                                        sign in and show who, and that the project is visible
  profile <dataset name or id> [-o file.json]   list the dataset's attributes and metrics (for writing a spec)
  check <spec.json>                             validate the spec against the dataset; builds nothing
  build <spec.json> [--no-verify]               build and save the dashboard, then check every item

Sign-in and settings are the platform's: MSTR_BASE, MSTR_PROJECT_ID / MSTR_PROJECT_NAME and MSTR_AUTH_METHOD or
--auth-method (skills/strategy-platform/scripts/strategy_auth.py; `strategy_auth.py login` signs in once).
Tokens and passwords are never printed.
"""
import argparse
import json
import os
import sys
from pathlib import Path

from .build import Builder, BuildError, resolve_dataset
from .spec import SpecError, check_structure
from .transport import Connection, StrategyError

AUTH = {'method': None}


def _connect():
    return Connection.from_env(auth_method=AUTH['method'])


def cmd_whoami(args):
    with _connect() as conn:
        u = conn.user()
        print(f'Signed in as {u.get("fullName") or u.get("username")} ({conn.signin.method if conn.signin else "?"})')
        print(f'Project {conn.project_id}: OK')


def cmd_profile(args):
    with _connect() as conn:
        ds = {'id': args.dataset} if len(args.dataset) == 32 and args.dataset.isalnum() else {'name': args.dataset}
        ds_id, ds_name = resolve_dataset(conn, ds)
        ao = conn.cube(ds_id)['definition']['availableObjects']
        prof = {'dataset': {'id': ds_id, 'name': ds_name},
                'attributes': [{'name': a['name'], 'id': a['id'],
                                'forms': [f.get('name') for f in a.get('forms', [])]} for a in ao.get('attributes', [])],
                'metrics': [{'name': m['name'], 'id': m['id']} for m in ao.get('metrics', [])]}
    out = json.dumps(prof, indent=1)
    if args.output:
        Path(args.output).write_text(out + '\n')
        print(f'{len(prof["attributes"])} attributes, {len(prof["metrics"])} metrics -> {args.output}')
    else:
        print(out)


def _load(path):
    """Load a spec. A spec's "project_id" overrides MSTR_PROJECT_ID for this run."""
    spec = json.loads(Path(path).read_text(encoding='utf-8-sig'))  # -sig: Windows PowerShell 5.1 writes a BOM
    if spec.get('project_id'):
        os.environ['MSTR_PROJECT_ID'] = spec['project_id']
    return spec


def cmd_check(args):
    spec = _load(args.spec)
    problems = check_structure(spec)
    if problems:
        _fail(problems)
    with _connect() as conn:
        b = Builder(conn, spec, log=lambda *_: None)
        try:
            b.prepare()
        except SpecError as e:
            _fail(e.problems)
    n = sum(len(p['items']) for p in spec['pages'])
    print(f'OK: {len(spec["pages"])} page(s), {n} item(s); every name resolves against {b.ds_name!r}')


def cmd_build(args):
    spec = _load(args.spec)
    problems = check_structure(spec)
    if problems:
        _fail(problems)
    with _connect() as conn:
        b = Builder(conn, spec)
        print(f'Building {spec["name"]!r}')
        try:
            r = b.run(verify=not args.no_verify)
        except SpecError as e:
            _fail(e.problems)
        except BuildError as e:
            print(f'\nFAILED at {e}\nNothing was saved (the draft was never saved, so there is nothing to delete).')
            sys.exit(1)
    bad = [x for x in r['report'] if not x[2]]
    print(f'\nSaved {r["name"]!r}  id {r["id"]}')
    print(f'{r["seconds"]}s, {r["edits"]} edit calls, {r["calls"]} requests')
    for name, secs in r['timings']:
        print(f'  {secs:6.1f}s  {name}')
    if r['report']:
        print('\nCheck of the saved dashboard:')
        for iid, key, ok, detail in r['report']:
            print(f'  [{"OK" if ok else "MISS"}] {iid} ({key}): {detail}')
        print(f'\n{len(r["report"]) - len(bad)} of {len(r["report"])} items OK')
    sys.exit(1 if bad else 0)


def _fail(problems):
    print('Spec problems:')
    for p in problems:
        print('  - ' + p)
    sys.exit(2)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='dashboard.py', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--auth-method', default=os.environ.get('MSTR_AUTH_METHOD') or None,
                    help='sign-in method (strategy_auth.py: auto, api-token, password, ldap, sso, ...)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('whoami', help='sign in and check the project').set_defaults(fn=cmd_whoami)
    p = sub.add_parser('profile', help="list a dataset's attributes and metrics")
    p.add_argument('dataset')
    p.add_argument('-o', '--output')
    p.set_defaults(fn=cmd_profile)
    p = sub.add_parser('check', help='validate a spec against its dataset; builds nothing')
    p.add_argument('spec')
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser('build', help='build, save and verify a dashboard')
    p.add_argument('spec')
    p.add_argument('--no-verify', action='store_true')
    p.set_defaults(fn=cmd_build)
    args = ap.parse_args(argv)
    AUTH['method'] = args.auth_method
    try:
        args.fn(args)
    except StrategyError as e:
        print(f'Error: {e}')
        sys.exit(1)


if __name__ == '__main__':
    main()
