#!/usr/bin/env python3
"""Keep everything in step after a change: python3 tools/build.py [--check]

1. Copies the workflows, .cmd files and docker-compose.yml into the guide page.
2. Makes the PDF from the guide page (needs Node with Playwright).
3. Builds the share zip.
It stops if a file holds something that looks like a real key or ID.
--check does step 1 and the key check without writing anything.
"""
import html, json, re, subprocess, sys, tempfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / 'lead-qualifier'
GUIDE = KIT / 'guide' / 'index.html'
PDF = KIT / 'n8n-lead-qualifier-guide.pdf'
ZIP = KIT / 'n8n-lead-qualifier-kit.zip'
BUILDER = ROOT / 'workflow-builder'
BUILDER_FILES = [BUILDER / 'workflow-builder.json', BUILDER / 'how-to-use.txt']
CMDS = ['start-n8n.cmd', 'stop-n8n.cmd', 'backup-n8n.cmd', 'restore-n8n.cmd']
# text in the guide just before a code block -> the file that belongs in it
BLOCKS = {
    'id="step-9"': KIT / 'docker-compose.yml',
    'id="first-1"': KIT / 'first-workflow.json',
    'You can also save the text as a file and use': KIT / 'lead-qualifier.workflow.json',
    'id="step-62"': BUILDER / 'workflow-builder.json',
    'id="gflow-1"': KIT / 'google-form-leads.workflow.json',
    'id="sum-1"': KIT / 'daily-summary.workflow.json',
    **{f"<details class='files'><summary><b>{name}</b>": KIT / name for name in CMDS},
}
SECRETS = {
    'Google key': r'AIza[\w-]{35}', 'Google client secret': r'GOCSPX-[\w-]{20,}', 'Telegram token': r'\b\d{8,10}:[\w-]{35}\b',
    'JSON web token': r'eyJ[\w-]{15,}\.[\w-]{15,}\.', 'GitHub token': r'\bgh[pousr]_\w{30,}',
    'sheet link': r'spreadsheets/d/[\w-]{30,}', 'Tailscale address': r'\b(?!YOUR-PC|your-pc)[\w-]+\.(?!YOUR-TAILNET|your-tailnet)[\w-]+\.ts\.net',
}


def read(path):
    return path.read_bytes().decode('utf8').replace('\r\n', '\n')


def sync(page):
    for anchor, path in BLOCKS.items():
        assert page.count(anchor) == 1, f'{anchor!r} is in the guide {page.count(anchor)} times'
        start = page.index('<code>', page.index('<pre', page.index(anchor))) + 6
        end = page.index('</code></pre>', start)
        page = page[:start] + html.escape(read(path)) + page[end:]
    return page


def check():
    files = [*KIT.glob('*.json'), *KIT.glob('*.cmd'), *KIT.glob('*.txt'), KIT / 'docker-compose.yml', *BUILDER_FILES]
    for path in files:
        text = read(path)
        for what, pattern in SECRETS.items():
            assert not re.search(pattern, text), f'{path.name} holds something that looks like a {what}'
        if path.suffix == '.json':
            for node in json.loads(text)['nodes']:
                assert not any(c.get('id') for c in node.get('credentials', {}).values()), f"{path.name}: {node['name']} is linked to a real credential"
        if path.suffix == '.cmd':
            raw = path.read_bytes()
            assert raw.count(b'\n') == raw.count(b'\r\n'), f'{path.name} needs Windows line endings'
    assert 'https://YOUR-PC.YOUR-TAILNET.ts.net/' in read(KIT / 'docker-compose.yml'), 'docker-compose.yml is filled in'


def for_pdf(page):
    def swap(old, new, count=1):
        nonlocal page
        assert page.count(old) == count, f'{old[:80]!r} is in the guide {page.count(old)} times'
        page = page.replace(old, new)

    def cut(pattern, new=''):
        nonlocal page
        page, found = re.subn(pattern, lambda m: new, page, flags=re.S)
        assert found, pattern

    def drop_block(anchor):
        nonlocal page
        start = page.index("<li class='sub'>", page.index(anchor))
        end = page.index('</pre></div></div></li>', start) + len('</pre></div></div></li>')
        page = page[:start] + page[end:]

    for anchor in ('id="first-1"', 'id="step-62"', 'id="gflow-1"', 'id="sum-1"'):
        drop_block(anchor)
    cut(r'<nav.*?</nav>')
    cut(r'<script>.*?</script>')
    cut(r'<button type="button" class="copy">Copy</button>')
    cut(r'<p><button[^>]*id="all".*?</p>')
    cut(r"<div[^>]*><details class='files'>.*?</details></div>")
    paste = 'In n8n, make a new workflow, click the empty canvas and press <b>Ctrl+V</b>.'
    copy = 'Open <b>{}</b> with Notepad. Press <b>Ctrl+A</b>, then <b>Ctrl+C</b>.'
    swap('Everything you need is on this page, including the finished workflow to copy. ', '')
    swap('<h3>What you need first</h3>', '''<div class="box"><p>This PDF comes with a set of files. If you received only the PDF, ask the person who sent it for the others.</p><ul>
<li><b>first-workflow.json</b> is the tiny practice workflow after Step C.</li>
<li><b>lead-qualifier.workflow.json</b> is the lead qualifier from Part 3.</li>
<li><b>docker-compose.yml</b> starts n8n in Step C.</li>
<li><b>workflow-builder.json</b>, in the workflow-builder folder, is the builder from Part 8.</li>
<li><b>google-form-leads.workflow.json</b> is the Google Form workflow from Part 9.</li>
<li><b>daily-summary.workflow.json</b> is the daily summary from Part 10.</li>
<li><b>start-n8n.cmd</b>, <b>stop-n8n.cmd</b>, <b>backup-n8n.cmd</b> and <b>restore-n8n.cmd</b> are double-click files. Step C explains them.</li>
<li><b>copy-paste.txt</b> holds every command and sheet heading. Copy from there, because text copied out of a PDF can lose spaces, tabs and line breaks.</li></ul></div>
<h3>What you need first</h3>''')
    swap('Tick the boxes as you go. The ticks are saved in your own browser, so you can close the page and carry on later.', 'Tick the boxes as you go if you print this.')
    swap('Share this page freely,', 'Share this guide and its files freely,')
    swap('Open Notepad, paste the text below, and replace <b>YOUR-PC.YOUR-TAILNET.ts.net</b> with your own address.', 'Put the <code>docker-compose.yml</code> file that came with this PDF into that folder. Open it with Notepad and replace <b>YOUR-PC.YOUR-TAILNET.ts.net</b> with your own address.')
    swap('Choose File, Save as. Set “Save as type” to <b>All files</b>, name it <code>docker-compose.yml</code> and save it in <code>C:\\n8n</code>.', 'Save the file. Its name must stay <code>docker-compose.yml</code>, without .txt at the end.')
    swap(' If you have only this page, paste each one into Notepad and save it under its name, with “Save as type” set to All files.', '')
    swap('Press <b>Copy</b> on the block below. In n8n, click', copy.format('first-workflow.json') + ' In n8n, click')
    for n in (15, 5):
        swap(f'Click cell A1 and paste this line. It fills {n} columns.', f'Click cell A1 and paste the matching line from <code>copy-paste.txt</code>. It fills {n} columns, one word in each.')
    swap('Press <b>Copy</b> on the block below.</label>', copy.format('lead-qualifier.workflow.json') + '</label>')
    start = page.index('<p>You can also save the text as a file and use')
    end = page.index('</pre></div>', start) + len('</pre></div>')
    page = page[:start] + '<p>The <b>…</b> menu of a new workflow also has <b>Import JSON</b>, if you prefer that. The ID fields are blank on purpose, and no secrets are inside.</p>' + page[end:]
    for block, name in (('builder', 'workflow-builder.json'), ('form', 'google-form-leads.workflow.json'), ('summary', 'daily-summary.workflow.json')):
        swap(f'Press <b>Copy</b> on the {block} block below. {paste}', f'{copy.format(name)} {paste}')
    page = re.sub(r'<details\b(?![^>]*\bopen)', '<details open', page)
    return page.replace('</style>', '''
@page{size:A4;margin:16mm 14mm 18mm}:root{color-scheme:light}body{font-size:13.5px}.w{max-width:none;padding-inline:0}
section{break-before:page;border:0;padding-block:0}header{padding:0}h1{font-size:34px}h2{font-size:26px}h3{font-size:17px;margin-top:22px}h2,h3,h4,summary{break-after:avoid}
.flow{grid-template-columns:repeat(2,minmax(0,1fr))}.flow li{font-size:13px}p,ul,ol,.box,.ticks{max-width:none}
.code pre{padding:10px 12px;max-height:none;overflow:visible;white-space:pre-wrap;overflow-wrap:anywhere}code{font-size:11px}
tr,figure,.box,.flow>div,li.tick{break-inside:avoid}.tick{padding:5px 0}.tick input{width:16px;height:16px}figure img{max-height:120mm;width:auto}
th,td{padding:6px 10px 6px 0}summary{list-style:none;padding:10px 0;min-height:0}summary::-webkit-details-marker{display:none}</style>''', 1)


def make_pdf(page):
    script = '''const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({colorScheme:'light'});
await p.goto('file://'+process.argv[1],{waitUntil:'networkidle'});await p.evaluate(()=>document.fonts.ready);
await p.evaluate(async()=>{for(const i of document.images){i.loading='eager';await i.decode()}});
await p.pdf({path:process.argv[2],preferCSSPageSize:true,printBackground:true,tagged:true,outline:true,displayHeaderFooter:true,headerTemplate:'<span></span>',
footerTemplate:'<div style="font:9px sans-serif;width:100%;margin:0 14mm;display:flex;justify-content:space-between;color:#555"><span>Free lead qualifier in n8n</span><span class="pageNumber"></span></div>'});await b.close()})()'''
    with tempfile.NamedTemporaryFile('w', suffix='.html', dir=GUIDE.parent, encoding='utf8') as file:
        file.write(page)
        file.flush()
        subprocess.run(['node', '-e', script, file.name, str(PDF)], check=True)


def make_zip():
    files = [PDF, KIT / 'copy-paste.txt', KIT / 'docker-compose.yml', *sorted(KIT.glob('*.json')), *(KIT / c for c in CMDS)]
    with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED) as out:
        for path in files:
            out.write(path, f'n8n-lead-qualifier/{path.name}')
        for path in BUILDER_FILES:
            out.write(path, f'n8n-lead-qualifier/workflow-builder/{path.name}')


if __name__ == '__main__':
    check()
    old = GUIDE.read_text(encoding='utf8')
    new = sync(old)
    pdf_page = for_pdf(new)
    if '--check' in sys.argv:
        sys.exit('The guide is out of date. Run python3 tools/build.py' if old != new else print('All in step.'))
    GUIDE.write_text(new, encoding='utf8')
    make_pdf(pdf_page)
    make_zip()
    print('Built', PDF.name, 'and', ZIP.name)
