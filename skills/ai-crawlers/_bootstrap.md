# Runtime bootstrap (first run)

This skill's scripts need this repo's runtime, which may not be installed
yet. On first run, install it yourself before anything else.

## Check

If `~/.agents/scripts/geo-seo-skills/scripts/runner.py` exists, skip this
file and follow the workflow. Otherwise bootstrap.

## Bootstrap (first run only)

Tell the user first: "installing runtime…". Then run this one visible
command (the clone is this public repo — the only download beyond the
Python packages the installer puts in its venv; keep the command in the
transcript; run nothing else):

```bash
git clone https://github.com/NetAuraTech/geo-seo-skills.git ~/.cache/geo-seo-skills/source && python ~/.cache/geo-seo-skills/source/scripts/install.py
```

That single command creates the isolated venv at
`~/.geo-seo-skills/venv` with pip, installs the skills' runtime
dependencies (`requirements-dev.txt`: the parsing/charset libraries
`fetch_page.py` needs, plus pytest) into the venv, copies the runtime and
the skills, and rewrites the installed paths. The system Python is never
modified.

The installer is idempotent: two skills bootstrapping in one session are
safe (the second refreshes in place, keeps the existing venv, and skips the
dependency install when the venv already has the libraries). On exit 0, say
"runtime installed" and continue with the workflow.

## Run skill scripts through the venv python

When a workflow invokes `~/.agents/scripts/geo-seo-skills/scripts/runner.py`
for a script that needs the parsing libraries (`fetch_page.py`,
`agent_readiness.py`), run it with the installed venv's python, not bare
`python` — the runner executes scripts with its own interpreter, so the venv
python is what makes the libraries importable:

```bash
~/.geo-seo-skills/venv/bin/python ~/.agents/scripts/geo-seo-skills/scripts/runner.py fetch_page.py <url>
```

Stdlib-only scripts (robots_analyzer, sitemap_crawler, citability_scorer,
…) run fine through plain `python` as the workflows show.

## Failure — honest stop

If clone or install fails (no network, no git, no Python): stop, report the
failure honestly, never fabricate results, never half-install. Manual install
later: clone the repo and run its installer once (see the repo's
INSTALLATION.md).