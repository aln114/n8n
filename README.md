# Free AI lead qualifier with n8n

[n8n](https://n8n.io) is a tool that connects your apps so they do repetitive work for you. This project is a beginner guide and five ready-made workflows that run on your own Windows PC using free tools. No coding is needed.

1. **Lead qualifier:** someone fills in your contact form, and AI scores the lead and drafts a reply. You approve it in Telegram, and the reply waits in your Gmail drafts. Every lead is saved to a Google Sheet first, so a power cut or an AI problem doesn't lose it.
2. **Workflow builder:** type what you want in plain words. It makes a new n8n workflow and lists what you need to add or change.
3. **Tiny first workflow:** a practice run that needs no accounts, so you can see n8n work on day one.
4. **Google Form leads:** people fill in a free Google Form at any hour, and n8n picks up the answers when your PC is on.
5. **Daily summary:** one Telegram message a day with the leads that still need you.

![The lead qualifier workflow in n8n](lead-qualifier/guide/canvas.jpg)

## Start here

1. Download **[the kit (zip)](lead-qualifier/n8n-lead-qualifier-kit.zip)**: open the link and press the download button. It has the guide and every file you need.
2. Unzip it and open `n8n-lead-qualifier-guide.pdf`.
3. Follow the guide in order. Allow an afternoon for the first setup.

You can also [read the guide here](lead-qualifier/n8n-lead-qualifier-guide.pdf) first.

## What you need

- A 64-bit PC with Windows 11, or Windows 10 version 22H2, and 8 GB of memory
- A Google account
- Telegram on your phone

You don't need a payment card. The workflows run only while your PC is on. With the Google Form, leads wait in your sheet until then.

## What's in each folder

| File | What it is |
| --- | --- |
| **`lead-qualifier/`** | |
| [`n8n-lead-qualifier-kit.zip`](lead-qualifier/n8n-lead-qualifier-kit.zip) | The guide and all the setup files in one download |
| [`n8n-lead-qualifier-guide.pdf`](lead-qualifier/n8n-lead-qualifier-guide.pdf) | The step-by-step guide |
| [`guide/`](lead-qualifier/guide) | The same guide as a web page. Download it and open `index.html` |
| [`lead-qualifier.workflow.json`](lead-qualifier/lead-qualifier.workflow.json) | The workflow to import into n8n |
| [`first-workflow.json`](lead-qualifier/first-workflow.json) | The tiny practice workflow |
| [`google-form-leads.workflow.json`](lead-qualifier/google-form-leads.workflow.json) | Picks up answers from a Google Form |
| [`daily-summary.workflow.json`](lead-qualifier/daily-summary.workflow.json) | Tells you once a day which leads still need you |
| [`docker-compose.yml`](lead-qualifier/docker-compose.yml) | Starts n8n on your PC |
| [`start-n8n.cmd`](lead-qualifier/start-n8n.cmd), [`stop-n8n.cmd`](lead-qualifier/stop-n8n.cmd) | Double-click to start or stop n8n |
| [`backup-n8n.cmd`](lead-qualifier/backup-n8n.cmd), [`restore-n8n.cmd`](lead-qualifier/restore-n8n.cmd) | Save everything in n8n, or put a backup back |
| [`copy-paste.txt`](lead-qualifier/copy-paste.txt) | Every command from the guide, ready to copy |
| **`workflow-builder/`** | |
| [`workflow-builder.json`](workflow-builder/workflow-builder.json) | The builder to import into n8n |
| [`how-to-use.txt`](workflow-builder/how-to-use.txt) | How to set it up and use it |
| **`handoff/`** | |
| [`gemini-handoff.md`](handoff/gemini-handoff.md) | Project notes for continuing the work with another AI assistant |
| **For people who change the files** | |
| [`tests/run_tests.py`](tests/run_tests.py) | Runs the workflows in a real n8n with stand-ins for Google, Telegram and Gemini |
| [`tools/build.py`](tools/build.py) | Copies the changed files into the guide and rebuilds the PDF and the zip |

## Good to know

- **Tested so far:** the workflows were tested in n8n with stand-ins for the outside services, such as the AI. The Windows setup and real account sign-ins have not been tested yet, so run the guide's test steps before you rely on it.
- **Privacy:** Google may use text sent to its free AI to improve its products.
- **Keep your keys private:** the files here are blank templates. Never upload a copy that has your own keys, tokens or addresses in it, or anything from the `backups` folder.
