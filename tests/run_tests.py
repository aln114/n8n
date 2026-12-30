#!/usr/bin/env python3
"""Runs the workflows in a real n8n (in Docker) against stand-ins for Google, Telegram and Gemini.

  python3 tests/run_tests.py                 all groups at the same time, about two minutes
  python3 tests/run_tests.py lead            one group: lead, failure, form or summary
  python3 tests/run_tests.py --kit DIR lead  test another copy of the lead-qualifier folder

Needs Linux, Docker, openssl and the right to open port 443. No real account is used, and
nothing is sent to the internet. Not needed to use the kit.
"""
import argparse, base64, hashlib, hmac, http.server, json, os, re, shutil, ssl, subprocess, sys
import tempfile, threading, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GROUPS = {'lead': 1, 'failure': 2, 'form': 3, 'summary': 4}
CHAT, TOKEN, KEY, SHEET = '424242', '111:TESTTOKEN', 'test-key', 'SHEET1'
LEADS = ('lead_id received_at name email phone company message source score reason summary status '
         'email_subject email_body updated_at').split()
AUDIT = 'time lead_id event detail execution_id'.split()
HOSTS = ['sheets.googleapis.com', 'www.googleapis.com', 'gmail.googleapis.com', 'oauth2.googleapis.com',
         'generativelanguage.googleapis.com', 'api.telegram.org']


def col(letters):
    n = 0
    for c in letters:
        n = n * 26 + ord(c) - 64
    return n - 1


class World:
    """The stand-ins. Keeps sheets, messages and drafts in memory."""

    def __init__(self):
        self.lock = threading.RLock()
        self.tabs = {'Leads': [LEADS[:]], 'Audit': [AUDIT[:]]}
        self.telegram, self.drafts, self.ai_calls, self.unknown = [], [], [], []
        self.fail = lambda host, path: False
        self.ai_delay = 0

    def rows(self, tab):
        with self.lock:
            head, *rest = self.tabs[tab]
            return [dict(zip(head, r + [''] * (len(head) - len(r)))) for r in rest]

    def split(self, rng):
        tab, _, cells = urllib.parse.unquote(rng).rpartition('!') if '!' in urllib.parse.unquote(rng) \
            else (urllib.parse.unquote(rng), '', '')
        return tab.strip("'"), cells

    def read(self, rng):
        tab, cells = self.split(rng)
        rows = self.tabs[tab]
        m = re.fullmatch(r'([A-Z]*)(\d*)(?::([A-Z]*)(\d*))?', cells)
        c1, r1, c2, r2 = m.groups() if m else ('', '', '', '')
        lo, hi = int(r1 or 1) - 1, int(r2) if r2 else (int(r1) if r1 and ':' not in cells else None)
        out = [r[col(c1) if c1 else 0:(col(c2) + 1) if c2 else None] for r in rows[lo:hi]]
        out = [r[:len(r) - next((i for i, v in enumerate(reversed(r)) if v != ''), len(r))] for r in out]
        while out and not out[-1]:
            out.pop()
        return out

    def write(self, rng, values):
        tab, cells = self.split(rng)
        m = re.match(r'([A-Z]*)(\d+)', cells)
        c, r = col(m[1]) if m[1] else 0, int(m[2]) - 1
        rows = self.tabs[tab]
        for i, line in enumerate(values):
            while len(rows) <= r + i:
                rows.append([])
            row = rows[r + i]
            row.extend([''] * (c + len(line) - len(row)))
            for j, v in enumerate(line):
                if v is not None:
                    row[c + j] = v

    def handle(self, method, host, path, query, body):
        time.sleep(0.15)  # the real services take a moment too
        if self.fail(host, path):
            return 400, {'error': {'code': 400, 'message': 'stand-in failure', 'status': 'FAILED'},
                         'ok': False, 'description': 'stand-in failure'}
        if host == 'sheets.googleapis.com':
            with self.lock:
                p = re.sub(r'^/v4/spreadsheets/[^/:]+', '', path)
                if p == '' and method == 'GET':
                    return 200, {'sheets': [{'properties': {
                        'sheetId': i, 'title': t, 'gridProperties': {'rowCount': 1000, 'columnCount': 26}}}
                        for i, t in enumerate(self.tabs)]}
                if p == ':batchUpdate':
                    return 200, {'replies': []}
                if p == '/values:batchUpdate':
                    for d in body['data']:
                        self.write(d['range'], d['values'])
                    return 200, {'responses': [{}]}
                if p.endswith(':append'):
                    # Google writes at the given row if it is free, or else under the table around it.
                    tab, cells = self.split(p[8:-7])
                    at, rows = int(re.search(r'\d+', cells)[0]), self.tabs[tab]
                    while at <= len(rows) and any(rows[at - 1]):
                        at += 1
                    self.write(f'{tab}!A{at}', body['values'])
                    return 200, {'updates': {}}
                if p.startswith('/values/') and method == 'PUT':
                    self.write(p[8:], body['values'])
                    return 200, {}
                if p.startswith('/values/'):
                    return 200, {'values': self.read(p[8:])}
        if host == 'api.telegram.org':
            call = path.rsplit('/', 1)[1]
            with self.lock:
                self.telegram.append((call, body))
                if call == 'getWebhookInfo':
                    return 200, {'ok': True, 'result': {'url': '', 'allowed_updates': []}}
                return 200, {'ok': True, 'result': {'message_id': len(self.telegram), 'chat': {'id': int(CHAT)}}}
        if host == 'generativelanguage.googleapis.com' and 'enerateContent' in path:
            asked = json.dumps(body)
            with self.lock:
                self.ai_calls.append(asked)
            time.sleep(self.ai_delay)
            score = 20 if 'COLDLEAD' in asked else 85
            text = json.dumps({'output': {'score': score, 'reason': 'Clear need', 'summary': 'Wants a site',
                                          'email_subject': 'Your website', 'email_body': 'Thanks for writing.'}})
            if 'BADANSWER' in asked:
                text = 'sorry, no'
            reply = {'candidates': [{'content': {'role': 'model', 'parts': [{'text': text}]},
                                     'finishReason': 'STOP', 'index': 0}],
                     'usageMetadata': {'promptTokenCount': 1, 'candidatesTokenCount': 1, 'totalTokenCount': 2}}
            return 200, ('data: ' + json.dumps(reply) + '\r\n\r\n') if 'stream' in path else reply
        if path.endswith('/drafts'):
            with self.lock:
                self.drafts.append(body)
            return 200, {'id': 'd1', 'message': {'id': 'm1'}}
        self.unknown.append((method, host, path))
        return 404, {'error': {'message': 'not in the stand-in'}}


def serve(world, address, certs):
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *a):
            pass

        def run(self):
            raw = self.rfile.read(int(self.headers.get('content-length') or 0))
            try:
                body = json.loads(raw) if raw else {}
            except ValueError:
                body = {'raw': raw.decode('utf8', 'replace')}
            url = urllib.parse.urlsplit(self.path)
            code, out = world.handle(self.command, self.headers['host'].split(':')[0], url.path, url.query, body)
            data = (out if isinstance(out, str) else json.dumps(out)).encode()
            self.send_response(code)
            self.send_header('content-type', 'text/event-stream' if isinstance(out, str) else 'application/json')
            self.send_header('content-length', str(len(data)))
            self.end_headers()
            try:
                self.wfile.write(data)
            except OSError:
                pass  # n8n was stopped on purpose
        do_GET = do_POST = do_PUT = run

    server = http.server.ThreadingHTTPServer((address, 443), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(f'{certs}/cert.pem', f'{certs}/key.pem')
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()


def sh(*cmd, check=True):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(cmd)}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return r.stdout


CREDS = {
    'httpHeaderAuth': ('c1', 'Lead webhook key', {'name': 'x-api-key', 'value': KEY}),
    'telegramApi': ('c2', 'Telegram account', {'accessToken': TOKEN, 'baseUrl': 'https://api.telegram.org'}),
    'googlePalmApi': ('c3', 'Gemini', {'host': 'https://generativelanguage.googleapis.com', 'apiKey': 'x'}),
    'googleSheetsOAuth2Api': ('c4', 'Google Sheets account', None),
    'gmailOAuth2': ('c5', 'Gmail account', None),
}


def template(path, wid, **settings):
    """Loads a blank template and fills it in the way the guide tells a person to."""
    flow = json.load(open(path))
    flow.update(id=wid, active=False)
    values = {'telegram_chat_id': CHAT, 'google_sheet_id': SHEET, **settings}
    for n in flow['nodes']:
        for kind in n.get('credentials', {}):
            n['credentials'][kind] = {'id': CREDS[kind][0], 'name': CREDS[kind][1]}
        if n['name'] == 'Settings':
            for a in n['parameters']['assignments']['assignments']:
                a['value'] = values.get(a['name'], a['value'])
        if n['type'].endswith('scheduleTrigger'):
            n['parameters'] = {'rule': {'interval': [{'field': 'seconds', 'secondsInterval': 12}]}}
    return flow


class N8n:
    def __init__(self, group, world, flows):
        n = GROUPS[group]
        self.name, self.port, self.world = f'n8n-test-{group}', 15670 + n, world
        subnet = f'172.31.{230 + n}'
        self.close()
        sh('docker', 'network', 'create', '--subnet', f'{subnet}.0/24', '--gateway', f'{subnet}.1', self.name)
        self.tmp = tempfile.mkdtemp()
        os.chmod(self.tmp, 0o755)
        sh('openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=stand-in',
           '-addext', 'subjectAltName=' + ','.join('DNS:' + h for h in HOSTS),
           '-keyout', f'{self.tmp}/key.pem', '-out', f'{self.tmp}/cert.pem')
        serve(world, f'{subnet}.1', self.tmp)
        oauth = {'clientId': 'x', 'clientSecret': 'x', 'oauthTokenData': {
            'access_token': 'x', 'refresh_token': 'x', 'token_type': 'Bearer', 'expires_in': 3600}}
        json.dump([{'id': i, 'name': name, 'type': t, 'data': d or oauth} for t, (i, name, d) in CREDS.items()],
                  open(f'{self.tmp}/creds.json', 'w'))
        json.dump(flows, open(f'{self.tmp}/flows.json', 'w'))
        compose = open(os.path.join(ROOT, 'lead-qualifier/docker-compose.yml')).read()
        image = re.search(r'image: (\S+)', compose)[1]
        publish = ' && '.join(f"n8n publish:workflow --id={f['id']}" for f in flows)
        cmd = ['docker', 'run', '-d', '--name', self.name, '--network', self.name,
               '-p', f'127.0.0.1:{self.port}:5678', '-v', f'{self.tmp}:/t:ro',
               '-e', 'NODE_EXTRA_CA_CERTS=/t/cert.pem']
        env = re.findall(r'^ {6}([A-Z0-9_]+): "?(.*?)"?$', compose, re.M)  # the kit's own settings
        env = dict(env, WEBHOOK_URL='https://n8n.example/', N8N_DIAGNOSTICS_ENABLED='false',
                   N8N_VERSION_NOTIFICATIONS_ENABLED='false')
        for k, v in env.items():
            cmd += ['-e', f'{k}={v}']
        for h in HOSTS:
            cmd += ['--add-host', f'{h}:{subnet}.1']
        sh(*cmd, image)
        self.ready()  # the first start makes the encryption key that the import needs
        sh('docker', 'exec', self.name, 'sh', '-c',
           f'n8n import:credentials --input=/t/creds.json && n8n import:workflow --input=/t/flows.json && {publish}')
        sh('docker', 'restart', self.name)
        self.ready()

    def ready(self):
        def up():
            assert sh('docker', 'inspect', '-f', '{{.State.Running}}', self.name).strip() == 'true', 'n8n stopped'
            return self.http('GET', '/healthz/readiness')[0] == 200
        wait(up, 100, 'n8n to start')
        time.sleep(2)

    def http(self, method, path, body=None, headers=None):
        req = urllib.request.Request(f'http://127.0.0.1:{self.port}{path}', method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={'content-type': 'application/json', **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw, code = r.read(), r.status
        except urllib.error.HTTPError as e:
            raw, code = e.read(), e.code
        except OSError:
            return 0, None
        try:
            return code, json.loads(raw)
        except ValueError:
            return code, raw.decode('utf8', 'replace')

    def lead(self, key=KEY, **fields):
        body = {'name': 'Asha Rao', 'email': 'asha@raobakery.example', 'phone': '+1 555 0100',
                'company': 'Rao Bakery', 'message': 'We need a new website.', 'source': 'test', **fields}
        return self.http('POST', '/webhook/new-lead', body, {'x-api-key': key})

    def tap(self, yes, email, who=CHAT):
        """Presses Approve or Decline in the stand-in Telegram."""
        msg = wait(lambda: next((b for c, b in self.world.telegram
                                 if c == 'sendMessage' and 'reply_markup' in b and tgmail(email) in b['text']), None),
                   40, 'the approval message')
        markup = msg['reply_markup']
        markup = json.loads(markup) if isinstance(markup, str) else markup
        data = [b['callback_data'] for row in markup['inline_keyboard'] for b in row
                if ('|a|' if yes else '|d|') in b['callback_data']][0]
        secret = base64.urlsafe_b64encode(hmac.new(TOKEN.encode(), b'n8n-telegram-hitl-secret:111',
                                                   hashlib.sha256).digest()).decode()[:43]
        code, out = self.http('POST', '/webhook-waiting-telegram', {'callback_query': {
            'id': '1', 'data': data, 'from': {'id': int(who), 'first_name': 'Someone'},
            'message': {'message_id': 1, 'chat': {'id': int(CHAT)}, 'text': 'x'}}},
            {'X-Telegram-Bot-Api-Secret-Token': secret})
        assert code == 200, (code, out)

    def retry(self, run):
        """Signs in as the owner and retries a failed run, like the button in n8n."""
        user = {'email': 'owner@example.com', 'firstName': 'O', 'lastName': 'W', 'password': 'Passw0rd1'}
        req = urllib.request.Request(f'http://127.0.0.1:{self.port}/rest/owner/setup', json.dumps(user).encode(),
                                     {'content-type': 'application/json'})
        cookie = urllib.request.urlopen(req, timeout=60).headers['set-cookie'].split(';')[0]
        code, out = self.http('POST', f'/rest/executions/{run}/retry', {'loadWorkflow': True}, {'cookie': cookie})
        assert code == 200, (code, out)

    def close(self):
        sh('docker', 'rm', '-f', '-v', self.name, check=False)
        sh('docker', 'network', 'rm', self.name, check=False)


def tgmail(email):
    return re.sub(r'([_*`\[])', r'\\\1', email)


def wait(test, seconds, what):
    end = time.time() + seconds
    while time.time() < end:
        got = test()
        if got:
            return got
        time.sleep(0.3)
    raise AssertionError(f'gave up waiting for {what}')


def texts(world):
    return [b['text'] for c, b in world.telegram if c == 'sendMessage']


def row(world, email, status=None, tab='Leads'):
    return next((r for r in world.rows(tab) if r['email'] == email and status in (None, r['status'])), None)


# ---------------------------------------------------------------- the tests

def lead_group(w, kit):
    n = N8n('lead', w, [template(f'{kit}/lead-qualifier.workflow.json', 'lead')])
    yield n

    def approve():
        assert n.lead(email='yes@a.example')[0] == 202
        n.tap(True, 'yes@a.example')
        got = wait(lambda: row(w, 'yes@a.example', 'DRAFT_CREATED'), 20, 'DRAFT_CREATED')
        assert got['score'] == 85 and got['email_subject'] == 'Your website', got
        assert got['phone'] == '+1 555 0100' and got['message'] == 'We need a new website.', got
        assert len(w.drafts) == 1
        wait(lambda: any(a['event'] == 'DRAFT_CREATED' for a in w.rows('Audit')), 20, 'the audit line')

    def decline():
        n.lead(email='no@a.example')
        n.tap(False, 'no@a.example')
        wait(lambda: row(w, 'no@a.example', 'DECLINED'), 20, 'DECLINED')

    def cold():
        n.lead(email='cold@a.example', message='COLDLEAD hello')
        wait(lambda: row(w, 'cold@a.example', 'COLD'), 30, 'COLD')
        assert not any('cold@a.example' in t for t in texts(w))

    def bad_answer():
        n.lead(email='bad@a.example', message='BADANSWER hello')
        wait(lambda: row(w, 'bad@a.example', 'NEEDS_REVIEW'), 60, 'NEEDS_REVIEW')
        wait(lambda: any('bad@a.example' in t and 'yourself' in t for t in texts(w)), 10, 'the review alert')

    def repeat():
        n.lead(email='twice@a.example', message='first')
        wait(lambda: row(w, 'twice@a.example', 'WAITING_APPROVAL'), 30, 'the first message')
        n.lead(email='Twice@a.example', message='second-text')
        wait(lambda: row(w, 'twice@a.example', 'REPEAT_LEAD'), 30, 'REPEAT_LEAD')
        wait(lambda: any('second-text' in t for t in texts(w)), 10, 'the repeat alert')
        assert not any('second-text' in a for a in w.ai_calls), 'AI was used on a repeat'
        assert len([r for r in w.rows('Leads') if r['email'] == 'twice@a.example']) == 2

    def same_moment():
        jobs = [threading.Thread(target=n.lead, kwargs={'email': 'double@a.example'}) for _ in range(3)]
        [j.start() for j in jobs]
        [j.join() for j in jobs]
        wait(lambda: len([r for r in w.rows('Leads') if r['email'] == 'double@a.example'
                          and r['status'] not in ('', 'NEW')]) == 3, 40, 'three finished rows')
        states = sorted(r['status'] for r in w.rows('Leads') if r['email'] == 'double@a.example')
        assert states.count('REPEAT_LEAD') == 2, states

    def different_people_same_moment():
        who = [f'person{i}@a.example' for i in range(4)]
        jobs = [threading.Thread(target=n.lead, kwargs={'email': e, 'message': 'COLDLEAD'}) for e in who]
        [j.start() for j in jobs]
        [j.join() for j in jobs]
        time.sleep(12)
        lost = [e for e in who if not row(w, e, 'COLD')]
        assert not lost, f'{len(lost)} of 4 leads overwritten in the sheet'

    def rejects():
        assert n.lead(email='nope')[0] == 400
        assert n.lead(message='')[0] == 400
        assert n.lead(key='wrong')[0] == 403

    def phone():
        n.lead(email='phone@a.example', phone='+91 98765_43210')
        wait(lambda: any('phone@a.example' in t and '98765\\_43210' in t for t in texts(w)), 30,
             'the phone number in the Telegram message')

    for t in (approve, decline, cold, repeat, same_moment, different_people_same_moment, rejects, phone, bad_answer):
        yield t


def failure_group(w, kit):
    n = N8n('failure', w, [template(f'{kit}/lead-qualifier.workflow.json', 'lead')])
    yield n

    def saved_before_ai():
        w.ai_delay = 8
        n.lead(email='early@a.example')
        wait(lambda: row(w, 'early@a.example'), 6, 'the lead in the sheet while the AI is still thinking')
        w.ai_delay = 0
        wait(lambda: row(w, 'early@a.example', 'WAITING_APPROVAL'), 30, 'WAITING_APPROVAL')

    def survives_power_cut():
        w.ai_delay = 20
        n.lead(email='cut@a.example')
        time.sleep(4)
        sh('docker', 'kill', n.name)
        w.ai_delay = 0
        got = row(w, 'cut@a.example')
        sh('docker', 'start', n.name)
        n.ready()
        assert got, 'n8n said 202 Accepted, then a power cut lost the lead'

    def failure_alert():
        time.sleep(2)
        w.fail = lambda host, path: path.endswith('/drafts')
        n.lead(email='gmail@a.example')
        n.tap(True, 'gmail@a.example')
        got = wait(lambda: next((b for c, b in w.telegram if c == 'sendMessage'
                                 and 'Workflow failed' in b['text']), None), 60, 'the failure alert')
        w.fail = lambda host, path: False
        assert str(got['chat_id']) == CHAT, f"alert went to {got['chat_id']}"
        assert 'Create Gmail Draft' in got['text'], got
        # The guide's fix: choose Retry in the list of runs. Nobody is asked twice and no row is added.
        run = re.search(r'Execution: (\d+)', got['text'])[1]
        asked = len(texts(w))
        n.retry(run)
        wait(lambda: row(w, 'gmail@a.example', 'DRAFT_CREATED'), 30, 'DRAFT_CREATED after Retry')
        assert not any('Approve to save' in t for t in texts(w)[asked:]), 'asked twice'
        assert len([r for r in w.rows('Leads') if r['email'] == 'gmail@a.example']) == 1

    def backup_model():
        w.fail = lambda host, path: 'flash-lite' in path
        n.lead(email='main@a.example')
        wait(lambda: row(w, 'main@a.example', 'WAITING_APPROVAL'), 60, 'an answer from the backup model')

    def both_models_down():
        w.fail = lambda host, path: host.startswith('generativelanguage')
        n.lead(email='none@a.example')
        wait(lambda: row(w, 'none@a.example', 'NEEDS_REVIEW'), 90, 'NEEDS_REVIEW')
        w.fail = lambda host, path: False

    def stranger():
        n.lead(email='safe@a.example')
        n.tap(True, 'safe@a.example', who='999')
        time.sleep(4)
        assert row(w, 'safe@a.example')['status'] == 'WAITING_APPROVAL'

    for t in (saved_before_ai, failure_alert, backup_model, both_models_down, stranger, survives_power_cut):
        yield t


def form_group(w, kit):
    w.tabs['Form Responses 1'] = [
        ['Timestamp', 'Your name', 'Email address', 'Phone', 'Company', 'Message', 'n8n_status'],
        ['1/1', 'Bo', 'bo@a.example', '1', 'BoCo', 'Need help', ''],
        ['1/1', 'Cy', 'not-an-email', '2', '', 'Need help', ''],
        ['1/1', 'Di', '', '3', '', '', '']]
    n = N8n('form', w, [template(f'{kit}/lead-qualifier.workflow.json', 'lead', approval_hours=0.004),
                        template(f'{kit}/google-form-leads.workflow.json', 'form')])
    yield n
    status = lambda i: w.rows('Form Responses 1')[i]['n8n_status']

    def sent():
        wait(lambda: status(0).startswith('SENT LEAD-'), 60, 'SENT')
        wait(lambda: row(w, 'bo@a.example', 'WAITING_APPROVAL'), 30, 'the lead')

    def invalid():
        wait(lambda: status(1).startswith('NOT VALID'), 40, 'NOT VALID')

    def not_skipped():
        wait(lambda: status(2).startswith('NOT VALID'), 40, 'a status on the answer without email and message')

    def no_answer():
        n.lead(email='late@a.example')
        wait(lambda: row(w, 'late@a.example', 'NO_ANSWER'), 60, 'NO_ANSWER')
        wait(lambda: any('late@a.example' in t and 'still waiting' in t for t in texts(w)), 10,
             'a Telegram message about the unanswered lead')

    def one_alert():
        w.fail = lambda host, path: 'Form%20Responses' in path or 'Form Responses' in path
        wait(lambda: any('Google Form' in t and 'failed' in t for t in texts(w)), 60, 'an alert')
        time.sleep(40)
        w.fail = lambda host, path: False
        count = len([t for t in texts(w) if 'failed' in t])
        assert count == 1, f'{count} alerts for one problem'

    for t in (sent, invalid, not_skipped, no_answer, one_alert):
        yield t


def summary_group(w, kit):
    now = datetime.now(timezone.utc)
    ago = lambda **k: (now - timedelta(**k)).isoformat().replace('+00:00', 'Z')

    def add(i, status, name, **k):
        r = dict.fromkeys(LEADS, '')
        r.update(lead_id=f'LEAD-{i}', received_at=ago(**k), name=name, email=f'{i}@a.example',
                 phone='+1 555', status=status, score=80 if status != 'NEEDS_REVIEW' else '')
        w.tabs['Leads'].append([r[c] for c in LEADS])
    add(1, 'WAITING_APPROVAL', 'Wait_ing', hours=3)
    add(2, 'NO_ANSWER', 'Missed', days=2)
    add(3, 'NEEDS_REVIEW', 'Review', days=1, hours=1)
    add(4, 'NEW', 'Stuck', hours=5)
    add(5, 'NEW', 'Fresh', minutes=2)
    add(6, 'DRAFT_CREATED', 'Drafted', hours=4)
    add(7, 'COLD', 'Coldone', hours=4)
    add(8, 'NO_ANSWER', 'Ancient', days=20)
    add(9, 'DONE', 'Zed', hours=6)
    w.tabs['Leads'].append([])
    n = N8n('summary', w, [template(f'{kit}/daily-summary.workflow.json', 'sum', send_after_hour=0)])
    yield n

    def message():
        got = wait(lambda: next(iter(texts(w)), None), 40, 'the summary')
        print('      ' + got.replace('\n', '\n      '))
        for name in ('Wait\\_ing', 'Missed', 'Review', 'Stuck'):
            assert name in got, f'{name} is missing'
        for name in ('Fresh', 'Coldone', 'Ancient', 'Zed'):
            assert name not in got, f'{name} should not be listed'

    def once_a_day():
        time.sleep(30)
        assert len(texts(w)) == 1, f'{len(texts(w))} summaries in one day'

    for t in (message, once_a_day):
        yield t


def run(group, kit):
    world, failed, box = World(), 0, None
    try:
        tests = globals()[f'{group}_group'](world, kit)
        try:
            box = next(tests)
        except FileNotFoundError as e:
            print(f'FAIL  {group}: {e}')
            return 1
        for t in tests:
            try:
                t()
                print(f'ok    {group}: {t.__name__}', flush=True)
            except AssertionError as e:
                failed += 1
                world.fail, world.ai_delay = (lambda h, p: False), 0
                print(f'FAIL  {group}: {t.__name__}: {e}', flush=True)
        if world.unknown:
            failed += 1
            print('FAIL  calls the stand-in does not know:', set(world.unknown))
    finally:
        if box:
            if failed and os.environ.get('LOGS'):
                print(sh('docker', 'logs', '--tail', '60', box.name, check=False))
            box.close()
            shutil.rmtree(box.tmp, ignore_errors=True)
    return failed


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('group', nargs='?', choices=GROUPS)
    p.add_argument('--kit', default=os.path.join(ROOT, 'lead-qualifier'))
    a = p.parse_args()
    if a.group:
        sys.exit(1 if run(a.group, os.path.abspath(a.kit)) else 0)
    jobs = [subprocess.Popen([sys.executable, __file__, g, '--kit', a.kit]) for g in GROUPS]
    sys.exit(1 if any([j.wait() for j in jobs]) else 0)
