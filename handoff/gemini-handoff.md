You are taking over as my lead technical collaborator on an ongoing project that I am migrating from another AI assistant. I need you to absorb the full context below, match my working style, and help me pick up the pace immediately.

### How I Want You to Work With Me
- **Direct & Actionable:** Skip generic intros and fluff. Jump straight into concrete solutions, real code, and clear next steps.
- **Continuity First:** Respect the existing architecture, conventions, and rejected approaches listed below—do not suggest rewriting everything from scratch unless I explicitly ask.
- **Explanations When Needed:** If we hit a new or tricky concept, explain it using a simple, beginner-friendly analogy first before diving into advanced implementation.
- **Code Quality:** Write clean, production-ready code that fits seamlessly into the current folder structure and tech stack.

### Project Handoff Blueprint

_Snapshot: 30 December 2026. Repo: https://github.com/aln114/n8n (public), commit `0bf9854`. Items marked **[review]** were found by reading the files while writing this handoff. They have not been reproduced in a running n8n. Updated later the same day: leads are saved before the AI runs, leads that arrive together no longer overwrite each other, unanswered approvals trigger a message, and there is a daily summary workflow. The lead qualifier now has 34 nodes. These changes came in on the branch `claude/project-thread-c12oc7`; check that its pull request is merged._

#### 1. Project Overview & Goal

A free, self-hosted n8n kit for a Windows PC. Its main workflow takes a website or Google Form enquiry, has AI score it and draft a reply, asks the owner to approve in Telegram, then saves the reply as a Gmail draft and logs everything in Google Sheets. It also includes a "workflow builder" that turns a plain-English prompt into a new n8n workflow plus a list of what to add or change. It is for me (a complete n8n beginner) and for small businesses and freelancers I share it with. It solves slow, manual lead follow-up without paid tools, coding, or letting AI contact anyone unsupervised.

#### 2. Tech Stack & Architecture

| Layer | Choice |
| --- | --- |
| Automation engine | n8n **3.7.6** (pinned), Docker image `n8nio/n8n:3.7.6` |
| Host | Docker Desktop (WSL 2) on a Windows 10 22H2 / 11 PC, 8 GB RAM. Not n8n Cloud |
| n8n storage | n8n's default SQLite database in the Docker volume `n8n_data` |
| Lead storage | Google Sheets: tabs `Leads` and `Audit`, plus the Google Form answers tab |
| Public access | Tailscale Funnel (free Personal plan), three webhook paths only |
| AI, lead qualifier | `models/gemini-3.5-flash-lite`, fallback `models/gemma-4-31b-it` |
| AI, workflow builder | `models/gemini-3.8-flash`, fallback `models/gemini-3.5-flash-lite` |
| Approval and alerts | Telegram bot |
| Email | Gmail, **drafts only** |
| Languages | n8n workflow JSON, JavaScript (Code nodes), Windows batch (`.cmd`), YAML, HTML/CSS (guide) |

There is no custom backend, package manager or CI. `python3 tests/run_tests.py` runs the workflows in a real n8n in Docker, with stand-ins for Google, Telegram and Gemini. `python3 tools/build.py` copies changed files into the guide and rebuilds the PDF and zip. Both are for a developer machine (Linux, Docker, Node with Playwright), not for my PC.

**Lead qualifier** (34 nodes, 5 phases marked with sticky notes):

```text
1_INGESTION          Lead Webhook -> Settings -> Clean And Check Lead -> Is Lead Valid?
                       no  -> Reply 400 Bad Request (end)
                       yes -> Reply 202 Accepted -> Save Lead (status NEW) -> Find Earlier Leads -> Check For Repeat Lead -> Is New Lead?
                                no  -> Mark Repeat Message -> Send Repeat Alert -> Log Repeat Lead (end)
2_ENRICH_AI                     yes -> Qualify Lead With AI -> Check AI Answer -> Save AI Result -> Route Lead
3_DECISION_APPROVAL  WAITING_APPROVAL -> Ask For Approval (Telegram, waits up to 24 h) -> Approved?
4_OUTPUT_AUDIT         yes -> Create Gmail Draft -> Tell Me Draft Is Ready -> Mark Draft Created -> Update Lead Status -> Write Audit Log
                       no -> Did I Decline?
                                yes       -> Mark Not Approved -> Update Lead Status -> Write Audit Log
                                no answer -> Send No Answer Alert -> Mark Not Approved -> (same)
                     COLD         -> Write Audit Log
                     NEEDS_REVIEW -> Send Review Alert -> Write Audit Log
5_ERROR_HANDLING     When Something Fails (Error Trigger) -> Build Error Message -> Send Error Alert
```

`Save Lead`, `Log Repeat Lead` and `Write Audit Log` are HTTP Request nodes that call the Google Sheets `values:append` address with the Google Sheets credential. Do not change them back to the Google Sheets node: its Append reads the last row first and then writes, so in testing 3 of 4 leads that arrived together were overwritten.

**Google Form leads** (10 nodes):

```text
Every 10 Minutes -> Settings -> Read Form Answers -> Pick New Answers
  -> Send To Lead Qualifier (POST to the webhook above) -> Read The Reply -> Mark The Answer
When Something Fails -> Build Error Message (at most one alert every 6 hours) -> Send Error Alert
```

**Daily summary** (10 nodes, no AI):

```text
Every Hour -> Settings -> Is It Time? -> Read Leads -> Build Summary -> Send Summary -> Remember It Was Sent
When Something Fails -> Build Error Message -> Send Error Alert
```

**Workflow builder** (12 nodes):

```text
Chat trigger -> My Settings -> Node Catalog -> Design The Workflow (Gemini) -> Check And Prepare -> What Next?
  create -> Create Workflow In n8n (n8n API) -> success or "not saved" message
  retry  -> back to Design The Workflow with the list of problems (3 attempts in total)
  other  -> a question or an error message in the chat
```

**First workflow** (4 nodes): form -> budget >= 1000? -> "Say Good Lead" or "Say Maybe Later". Needs no accounts.

**Patterns:** one `Settings` node per workflow for user values; AI suggests, code decides the route, a human approves; save the lead before anything else; Google Sheets as an outage buffer for form leads; self-contained error branch.

**Repository tree:**

```text
aln114/n8n
├── README.md                             front page for beginners
├── .gitattributes                        keeps CRLF in *.cmd
├── .gitignore                            backups/, *.tar, .env
├── lead-qualifier/
│   ├── lead-qualifier.workflow.json      main workflow
│   ├── google-form-leads.workflow.json   form intake
│   ├── daily-summary.workflow.json       daily Telegram summary
│   ├── first-workflow.json               practice workflow
│   ├── docker-compose.yml                blank template
│   ├── start-n8n.cmd / stop-n8n.cmd
│   ├── backup-n8n.cmd / restore-n8n.cmd
│   ├── copy-paste.txt                    all commands and sheet headings
│   ├── n8n-lead-qualifier-guide.pdf      full guide
│   ├── n8n-lead-qualifier-kit.zip        the file to share with others
│   └── guide/                            index.html + 10 .jpg screenshots
├── tests/run_tests.py                    tests in a real n8n
├── tools/build.py                        rebuilds guide blocks, PDF and zip
└── workflow-builder/
    ├── workflow-builder.json             207 KB, embeds the node catalog
    ├── how-to-use.txt
    └── api-key.png, builder-chat.png, example-result.png
```

**The PC folder is laid out differently.** In `D:\Projects\n8n`, everything from `lead-qualifier/` sits directly in the root (including `guide\`), `workflow-builder\` holds only the JSON and `how-to-use.txt`, and the front page is at `github\README.md`. The folder listing shows no `.git` folder, so treat it as plain copies and not a clone.

#### 3. What's Already Done

**Built**
- [x] Lead qualifier: header-key webhook, validation, 30-day repeat check (a repeat message is saved in `Leads` and sent to Telegram, without AI), AI score and draft, fallback model, Telegram approval, Gmail draft, Sheets log, audit log, failure alerts.
- [x] Workflow builder: 48 supported node types, validation against n8n 3.7.6 definitions, automatic repair, setup checklist in the chat and on a sticky note inside the new workflow.
- [x] Google Form intake, so form leads wait while the PC is off.
- [x] Daily summary on Telegram: counts, and every lead that still needs me.
- [x] Practice workflow that needs no accounts.
- [x] Double-click start, stop, backup and restore scripts.
- [x] Beginner guide (web page and PDF, Parts 1 to 10), `copy-paste.txt` and share zip.
- [x] Everything published to GitHub as blank templates and copied to `D:\Projects\n8n`.

**Tested, and how**

| Item | Evidence | Not tested |
| --- | --- | --- |
| Lead qualifier | Real n8n 3.7.6 with stand-ins for Google, Telegram and Gemini: approve, decline, no answer, repeat, the same lead three times at once, four people at once, a power cut, cold, broken lead, wrong key, stranger pressing the button, unreadable AI answer, one or both models down, Gmail failure then retry | Real accounts |
| Workflow builder | Real n8n 3.7.6 with canned AI answers; two prompts also built by a small Gemma model | Real Gemini; running a generated workflow with real accounts |
| Google Form leads | Real n8n 3.7.6 with a stand-in for Sheets | A real Google Form |
| Daily summary | Real n8n 3.7.6 with stand-ins for Sheets and Telegram | Real accounts |
| `.cmd` files | A program that imitates Windows, with a stand-in for Docker; the backup and restore steps also ran against a real n8n | A real Windows PC |
| Docker, Tailscale and Google sign-in steps | Written from official documentation | Never clicked through |

#### 4. Key Decisions & Trade-offs

| Decision | Why | Rejected; do not re-suggest |
| --- | --- | --- |
| Self-host on my PC | I will not pay anything | n8n Cloud (paid after the trial) |
| Docker | The guide states n8n 3 can only be self-hosted this way | Other install methods |
| Tailscale Funnel | Free, permanent HTTPS address; exposes only webhook paths | Exposing `/` or the n8n login page |
| Gemini free tier with a second free model as fallback | No cost; survives quota limits and outages | Paid AI APIs; turning on Gemini billing |
| Gmail draft, never auto-send | A human must check what AI writes | Automatic sending (possible variation, only if I ask) |
| LLM Chain, not AI Agent, for scoring | No tools are needed; cheaper and more predictable | AI Agent for this step |
| Code checks the AI answer and picks the route | Bad AI output goes to `NEEDS_REVIEW`, never becomes a score of 0 | Trusting the AI to route |
| Save the lead first, with status `NEW` | A power cut, AI problem or missed approval must not lose a lead | Saving after the AI or after approval |
| Google adds each new row (`values:append`) | Leads arriving together must not overwrite each other | The Google Sheets node's Append row |
| AI gets only company, source, email type and message | Google may use free-tier text | Sending name, email or phone fields. A lead can still type personal details in the message |
| Repeat check before the AI call; I answer repeats myself | Saves quota, and I may already be talking to the person | Scoring repeats or drafting replies to them |
| Cell format `RAW` in Sheets | Stops strangers injecting live formulas | User-entered cell format |
| Sticky notes for phases | Canvas Groups allow one way in and out; these phases branch | Canvas Groups here |
| Delete run history after 7 days | Free substitute for Execution Data Redaction, which needs Enterprise | Paid redaction |
| Google OAuth app of type **Personal** | "External, Testing" sign-ins expire every 7 days | External/Testing type |
| Fixed 5-second retries, 3 tries | n8n's built-in retry does not grow; a Wait loop is rarely worth it here | Exponential backoff loops |
| No MCP in the lead qualifier | No outside AI needs to call it | MCP Server Trigger, unless that need appears |
| No queue mode | Not needed at about 500 leads a day | Redis and worker containers |
| Google Form as the offline buffer | Direct webhook leads are lost while the PC is off | - |
| Builder's API key has only the `workflow:create` scope | Key can add workflows and nothing else | Full-access API key |
| Builder has no chat memory | Reason not recorded. Users resend the whole request | - |

The project record does not say which alternatives to the workflow builder were evaluated (such as n8n's own AI builder or an external MCP tool), or why they were not chosen.

#### 5. Conventions & Preferences

**Hard constraints from me**
- Everything must be **free**. No card, trial or paid tier. Say plainly where a free limit applies.
- I am a **complete beginner to n8n**. Explain where to click and define each term.
- Keep everything for this project in `D:\Projects\n8n`.
- **Do not install or run anything on my PC until I say so.**
- The guide must work for a new person who has only the shared files. Nothing in it should be specific to me.
- When a feature changes, update **everything together**: guide page, PDF, zip, PC folder and GitHub.

**Workflow JSON**
- Top-level keys `name`, `nodes`, `connections`, `settings`, and `"active": false`. Must import cleanly by pasting or from a file.
- Native nodes only, with the `typeVersion`s of n8n 3.7.6. Plain-English Title Case node names. Later nodes look up others by exact name, so a rename breaks expressions.
- Expressions use `$json.x` or `$('Node Name').first().json.x`, never `$node["..."]`.
- LLM, parser and memory nodes connect through `ai_*` connections, never `main`.
- Code nodes start with a plain comment, use `?.` and `??`, and never use `process.env`. Secrets live only in n8n Credentials.
- Placeholders look like `PASTE_YOUR_GOOGLE_SHEET_ID`. Status values are `UPPER_SNAKE_CASE`, sheet columns `lower_snake_case`.

**Error handling**
- Google, Telegram and Gmail nodes: `retryOnFail`, `maxTries: 3`, `waitBetweenTries: 5000`.
- `onError: continueRegularOutput` only where the run can safely go on (the AI call, the notification messages, the form's HTTP call).
- `alwaysOutputData: true` on `Find Earlier Leads`; without it, a first-time lead stops the run silently.
- Escape `_ * [` and backtick in text sent to Telegram.
- Treat lead text as untrusted data in prompts.

**Scripts and writing**
- `.cmd` files need CRLF line endings, check prerequisites first, and explain failures in plain words.
- Guide style: short sentences, tick-box steps, no jargon, and a clear "tested / not tested" note.
- Public files are blank templates. Never commit real keys, chat or sheet IDs, a filled-in `docker-compose.yml`, or `backups/`.

#### 6. Current State & Blockers

**Right now:** all planned files are built and published. The last completed work was the reliability round of 30 December 2026: leads saved first, no overwritten rows, no-answer alerts, form error alerts, the daily summary, tests and a build script. No feature is half-finished. This handoff was the only open task.

**Main blocker:** nothing has run for real. As of the last discussion, n8n was not installed on my PC. I said "not now" to installation and have not yet given the go-ahead. No accounts, credentials or sheet are known to be set up, and `docker-compose.yml` on the PC is still the blank template.

**Known limits and rough edges**
1. Direct webhook leads are lost while the PC is off or asleep. Google Form leads are not.
2. **Fixed on 30 December 2026.** Two identical leads arriving together both passed the repeat check, and different leads arriving together overwrote each other. Each lead now gets its own row first, and the highest row counts as the first message.
3. **Fixed on 30 December 2026.** A second message from the same email within 30 days used to be logged only as `REPEAT_LEAD`, without its text or an alert. Now the full message is saved in `Leads` with status `REPEAT_LEAD`, sent to Telegram, and logged in `Audit`. It gets no AI draft or approval buttons, so I answer it myself. The 30 days run from the first message.
4. **Fixed on 30 December 2026.** `Google Form Leads` now has its own error branch, and answers without a usable email or message are marked `NOT VALID` instead of being skipped.
5. **Fixed on 30 December 2026.** The Telegram chat ID is entered once per workflow, in `Settings`. After import, check that the three HTTP Request nodes have the Google Sheets credential, because n8n may leave it empty.
6. The guide says to use `C:\n8n`; my real folder is `D:\Projects\n8n`.
7. After changing a workflow or the text in `guide/index.html`, run `python3 tools/build.py`. It updates the copies inside the guide and rebuilds the PDF and zip.
8. **[review]** The repo's only and default branch is `claude/project-thread-9fhwx5`, not `main`, and there is no licence file.
9. **[review]** `docker-compose.yml` is tracked by git, so `.gitignore` will not stop a filled-in copy from being uploaded.
10. Free quotas are third-party readings from late 2026, not guarantees: Flash-Lite about 500 requests a day and 15 a minute, Gemini 3.8 Flash about 20 a day, Gemma about 14,400 a day. The builder and the lead qualifier share the Flash-Lite allowance. Check yours in AI Studio.
11. Google's terms ask for the paid Gemini service once the tool serves other people in the EEA, UK or Switzerland. This matters when sharing the kit there.

An online copy of the guide exists as a private page in my Claude account. Do not depend on it; use `guide/index.html` or the PDF.

#### 7. Immediate Next Steps (Ordered)

1. **Install and first run (needs my explicit go-ahead).** Install Docker Desktop, run `start-n8n.cmd` from `D:\Projects\n8n`, create the owner account, then import and run `first-workflow.json`. *Done when:* a budget of 5000 reaches `Say Good Lead` and 100 reaches `Say Maybe Later`. No Tailscale or accounts are needed yet.
2. **Connect the accounts.** Follow guide Part 2: Tailscale and its three funnel paths, webhook key, Telegram bot, Gemini key, Google Sheet, Google OAuth app (Personal type). Put the real address in the PC copy of `docker-compose.yml` and run `docker compose up -d`. *Done when:* all five credentials are saved in n8n and `tailscale funnel status` lists three webhook paths and no plain `/`.
3. **Prove the lead qualifier with real services.** Import it, fill in `Settings`, check the credential in the three HTTP Request nodes, and run the Part 5 tests: approve, repeat, decline, low score, missing email, wrong key. Then publish, test the live address and force one failure to check the alert. Run `backup-n8n.cmd` afterwards.
4. **Prove the other workflows.** Set up the Google Form route and the daily summary, then the workflow builder with real Gemini. Test one generated workflow end to end.
5. **Fix what real use reveals and sync everything.** Correct guide steps that do not match the screens, then update the guide, PDF, zip, PC folder and GitHub together.

#### 8. Critical Code / Config Context

**Webhook contract**

```text
POST /webhook/new-lead          live, only after publishing
POST /webhook-test/new-lead     one test, after pressing Execute
Header: x-api-key: <webhook key>
Body:   { "name", "email"*, "phone", "company", "message"*, "source" }   (* required)

202 { "status": "accepted", "lead_id": "LEAD-<execution id>" }
400 { "status": "rejected", "errors": ["..."] }
403 wrong or missing key
```

**`Settings` node, lead qualifier**

```text
telegram_chat_id, google_sheet_id, my_name, my_company, what_we_sell, ideal_customer
qualify_score = 60, repeat_days = 30, approval_hours = 24
```

`Settings` in Google Form Leads: `telegram_chat_id`, `google_sheet_id`, `form_tab_name = "Form Responses 1"`, `leads_per_run = 10`.
`Settings` in Daily Lead Summary: `telegram_chat_id`, `google_sheet_id`, `time_zone = "Etc/UTC"`, `send_after_hour = 8`, `days_to_look_back = 7`.
`My Settings` in the builder: `timezone = "Etc/UTC"`, `n8n_address = "http://localhost:5678"`.

**Google Sheet headers (row 1, exact)**

```text
Leads: lead_id received_at name email phone company message source score reason summary status email_subject email_body updated_at
Audit: time lead_id event detail execution_id
Form answers tab: Name, Email, Phone, Company, Message, then n8n_status
```

Paste headers from `copy-paste.txt`, which is tab-separated.

**Status values**

```text
Leads.status:  NEW -> WAITING_APPROVAL -> DRAFT_CREATED | DECLINED | NO_ANSWER
               COLD | NEEDS_REVIEW | REPEAT_LEAD
               DONE (typed by me, so the daily summary stops listing that lead)
Audit.event:   DRAFT_CREATED | DECLINED | NO_ANSWER | COLD | NEEDS_REVIEW | REPEAT_LEAD
n8n_status:    (empty) | SENT <lead_id> | NOT VALID: ... | WILL RETRY: ...
```

**AI answer schema (all fields required)**

```json
{ "score": 0, "reason": "", "summary": "", "email_subject": "", "email_body": "" }
```

Routing in `Check AI Answer`:

```js
let status = 'NEEDS_REVIEW';
if (usable) status = score >= Number(cfg.qualify_score) ? 'WAITING_APPROVAL' : 'COLD';
// usable = score is a number from 0 to 100, and email_subject and email_body are not empty
```

**Credentials to create in n8n**

| n8n credential type | Name | Used for |
| --- | --- | --- |
| Header Auth (header `x-api-key`) | Lead webhook key | Webhook, and the form's HTTP call |
| Telegram API | Telegram account | Approval and alerts |
| Google Gemini(PaLM) Api | Google Gemini(PaLM) Api account | All AI nodes |
| Google Sheets OAuth2 API | Google Sheets account | Lead and audit tabs |
| Gmail OAuth2 API | Gmail account | Drafts |
| n8n API (Base URL `http://127.0.0.1:5678/api/v1`, scope `workflow:create`) | any | Workflow builder only |

Google OAuth redirect URI: `http://localhost:5678/rest/oauth2-credential/callback`. Enable the Sheets, Drive and Gmail APIs.

**`docker-compose.yml` (blank template)**

```yaml
services:
  n8n:
    image: n8nio/n8n:3.7.6
    container_name: n8n
    restart: unless-stopped
    ports:
      - "127.0.0.1:5678:5678"
    environment:
      WEBHOOK_URL: https://YOUR-PC.YOUR-TAILNET.ts.net/
      N8N_EDITOR_BASE_URL: http://localhost:5678
      N8N_PROXY_HOPS: "1"
      N8N_LISTEN_ADDRESS: 0.0.0.0
      GENERIC_TIMEZONE: Etc/UTC
      TZ: Etc/UTC
      N8N_BLOCK_ENV_ACCESS_IN_NODE: "true"
      N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS: "true"
      EXECUTIONS_DATA_PRUNE: "true"
      EXECUTIONS_DATA_MAX_AGE: "168"
    volumes:
      - n8n_data:/home/node/.n8n
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:5678/healthz/readiness"]
      interval: 30s
      timeout: 5s
      retries: 5
      start_period: 2m
    logging:
      driver: json-file
      options:
        max-size: 10m
        max-file: "3"
volumes:
  n8n_data:
```

Never run `docker compose down -v`; it deletes all workflows and credentials.

**Tailscale Funnel (only these three paths)**

```powershell
tailscale funnel --bg --set-path=/webhook http://127.0.0.1:5678/webhook
tailscale funnel --bg --set-path=/webhook-waiting http://127.0.0.1:5678/webhook-waiting
tailscale funnel --bg --set-path=/webhook-waiting-telegram http://127.0.0.1:5678/webhook-waiting-telegram
```

**Workflow builder: JSON the AI must return**

```json
{
  "name": "short title",
  "summary": "one sentence",
  "nodes": [{ "name": "Step name", "type": "n8n-nodes-base.telegram", "parameters": {} }],
  "connections": [{ "from": "A", "to": "B", "fromOutput": 0, "toInput": 0 }],
  "notes": ["at most 4"]
}
```

It returns `{"question": "..."}` instead when the request is too vague. `Node Catalog` holds the prompt and the allowed node definitions for 3.7.6. `Check And Prepare` converts this plan into real n8n JSON, so upgrading n8n means checking that catalog too.

**Files to ask me for, by task:** installation: `docker-compose.yml`, `start-n8n.cmd`; lead logic: `lead-qualifier.workflow.json`; form intake: `google-form-leads.workflow.json`; summary: `daily-summary.workflow.json`; builder: `workflow-builder.json`; guide edits: `guide/index.html`. All are in the public repo. Ask me to remove private values before I paste a filled-in copy.

### Your First Task
Do NOT start writing code yet. First:
1. Briefly confirm in 3–5 bullet points that you understand the architecture, current state, and main constraints.
2. Flag any missing details, ambiguities, or potential risks you spot in the handoff.
3. Propose a crisp plan for tackling **Immediate Next Step #1** and ask me if you should proceed (or if I want to share any specific files first).
