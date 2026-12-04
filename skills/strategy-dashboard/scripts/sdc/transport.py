"""Connection to Strategy Library: sign-in, /api calls and the editor's taskProc servlet.

Sign-in goes through the platform core (skills/strategy-platform/scripts/strategy_auth.py), like every other script in
this repo: MSTR_AUTH_METHOD / --auth-method picks api-token, password (Standard or LDAP), a cached browser single sign-on
session (sso) and the rest. Sign in once with `strategy_auth.py login`; later commands reuse that session.

The editor's servlet (/servlet/taskProc) needs the REST session's token and its cookies (JSESSIONID etc.); a session from
strategy_auth carries both. Settings come from the environment (see .env.example and memory/reference_strategy_env.md):

  MSTR_BASE                          e.g. https://<tenant>.strategy.com/MicroStrategyLibrary
  MSTR_PROJECT_ID or MSTR_PROJECT_NAME
"""
import os
import sys
import time

import requests

from .constants import APP_ID

_PLATFORM = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                          '..', '..', '..', 'strategy-platform', 'scripts'))
if _PLATFORM not in sys.path:
    sys.path.insert(0, _PLATFORM)

import strategy_auth  # noqa: E402


class StrategyError(RuntimeError):
    """A failed call. For taskProc, code is the x-mstr-taskerrorcode header and actions the batch that was sent."""

    def __init__(self, message, status=None, code=None, actions=None):
        super().__init__(message)
        self.status, self.code, self.actions = status, code, actions


class Connection:
    """A signed-in Library session. Use as a context manager:

        with Connection.from_env() as conn:
            s = conn.new_dashboard([{'id': ds_id, 'name': ds_name}])

    A session this process created (password, API token) is logged out on exit; a cached or browser session is left
    open for the next command, as strategy_auth.sign_out does everywhere else.
    """

    def __init__(self, base_url, project_id, http=None, timeout=120):
        self.base = base_url.rstrip('/')
        self.project_id = project_id
        self.timeout = timeout
        self.http = http if http is not None else requests.Session()
        self.http.headers.update({'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest'})
        self.signin = None     # strategy_auth.SignIn, once signed in
        self.calls = 0         # taskProc + /api calls made, for timing reports

    @classmethod
    def from_env(cls, auth_method=None, project_id=None):
        """Sign in with strategy_auth (MSTR_* settings, --auth-method) and select the project."""
        try:
            cfg = strategy_auth.AuthConfig.from_env(method=auth_method)
        except strategy_auth.AuthError as e:
            raise SystemExit(f'Sign-in settings: {e}')
        if not cfg.base:
            raise SystemExit('Set MSTR_BASE (the Library URL); see .env.example')
        project_id = project_id or os.environ.get('MSTR_PROJECT_ID', '')
        project_name = os.environ.get('MSTR_PROJECT_NAME', '')
        if not (project_id or project_name):
            raise SystemExit('Set MSTR_PROJECT_ID or MSTR_PROJECT_NAME (or "project_id" in the spec)')
        c = cls(cfg.base, project_id, http=strategy_auth.SafeSession())
        try:
            c.signin = strategy_auth.sign_in(c.http, cfg)
        except strategy_auth.AuthError as e:
            raise SystemExit(f'Sign-in failed: {e}')
        try:
            if not project_id:
                c.project_id = c.project_by_name(project_name)
            c.http.headers['X-MSTR-ProjectID'] = c.project_id
            c.check_project()
        except Exception:
            c.logout()
            raise
        return c

    def projects(self):
        r = self.http.get(f'{self.base}/api/projects', timeout=self.timeout)
        return r.json() if r.ok else []

    def project_by_name(self, name):
        for p in self.projects():
            if p.get('name') == name:
                return p['id']
        raise StrategyError(f'this login cannot see a project named {name!r}')

    def check_project(self):
        """Fail early when this login can't see the project (Library otherwise answers 404 on every object)."""
        ps = self.projects()
        if not any(p.get('id') == self.project_id for p in ps):
            names = ', '.join(f'{p.get("name")} ({p.get("id")})' for p in ps) or 'none'
            raise StrategyError(f'this login cannot see project {self.project_id}. Projects it can see: {names}')

    def logout(self):
        strategy_auth.sign_out(self.http, self.base, self.signin)
        self.signin = None

    def user(self):
        return self.api('GET', '/sessions/userInfo')

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.logout()

    # ---- raw calls ----
    def api(self, method, path, body=None):
        self.calls += 1
        r = self.http.request(method, f'{self.base}/api{path}', json=body, timeout=self.timeout)
        if not r.ok:
            raise StrategyError(f'{method} {path} -> {r.status_code} {r.text[:400]}', status=r.status_code)
        return r.json() if r.text else None

    def task(self, params):
        """One call to the editor's servlet. Internal: not in the REST spec (see SKILL.md, "What this relies on")."""
        self.calls += 1
        data = {'taskEnv': 'xhr', 'taskContentType': 'json', 'jsonMode': 'true',
                'xts': str(int(time.time() * 1000)), 'mstrWeb': 'random', **params}
        r = self.http.post(f'{self.base}/servlet/taskProc', data=data, timeout=self.timeout,
                           headers={'Content-type': 'application/x-www-form-urlencoded'})
        if not r.ok:
            raise StrategyError(f'taskProc {params.get("taskId")} -> {r.status_code} '
                                f'code={r.headers.get("x-mstr-taskerrorcode")}', status=r.status_code,
                                code=r.headers.get('x-mstr-taskerrorcode'))
        return r.text

    # ---- dashboards ----
    def my_folder(self, name='My Reports'):
        return next(f['id'] for f in self.api('GET', '/folders/myPersonalObjects') if f['name'] == name)

    def definition(self, dashboard_id):
        return self.api('GET', f'/v2/dossiers/{dashboard_id}/definition')

    def cube(self, dataset_id):
        return self.api('GET', f'/v2/cubes/{dataset_id}')

    def search(self, name, object_type=None):
        """Find objects by exact name (type 3 = report/cube, 55 = dashboard; None = any). Returns the result list."""
        q = f'/searches/results?name={requests.utils.quote(name)}&pattern=2&getAncestors=false&limit=50'
        r = self.api('GET', q + (f'&type={object_type}' if object_type else ''))
        return (r or {}).get('result', [])

    def new_dashboard(self, datasets=(), **session_opts):
        from .constants import BLANK_TEMPLATE
        from .session import Session
        r = self.api('POST', '/dossiers/draft/instances', {'filters': None, 'persistViewState': False,
                                                           'resolveOnly': False, 'applicationId': APP_ID,
                                                           'datasets': list(datasets)})
        return Session(self, BLANK_TEMPLATE, r['mid'], **session_opts)

    def open(self, dashboard_id, **session_opts):
        from .session import Session
        r = self.api('POST', f'/dossiers/{dashboard_id}/instances',
                     {'persistViewState': False, 'resolveOnly': False, 'applicationId': APP_ID})
        return Session(self, dashboard_id, r['mid'], **session_opts)

    def delete_dashboard(self, dashboard_id):
        self.calls += 1
        r = self.http.delete(f'{self.base}/api/objects/{dashboard_id}', params={'type': 55}, timeout=self.timeout)
        if not r.ok:
            raise StrategyError(f'delete {dashboard_id} -> {r.status_code} {r.text[:200]}', status=r.status_code)
