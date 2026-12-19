# Runtime bootstrap (first run)

This skill's scripts need this repo's runtime, which may not be installed
yet. On first run, install it yourself before anything else.

## Check

If `~/.agents/scripts/geo-seo-skills/scripts/runner.py` exists, skip this
file and follow the workflow. Otherwise bootstrap.

## Bootstrap (first run only)

Tell the user first: "installing runtime…". Then run this one visible
command (the clone is this public repo — the only download; keep the command
in the transcript; run nothing else):

```bash
git clone https://github.com/NetAuraTech/geo-seo-skills.git ~/.cache/geo-seo-skills/source && python ~/.cache/geo-seo-skills/source/scripts/install.py
```

The installer is idempotent: two skills bootstrapping in one session are safe
(the second refreshes in place, keeps the existing venv). On exit 0, say
"runtime installed" and continue with the workflow.

## Failure — honest stop

If clone or install fails (no network, no git, no Python): stop, report the
failure honestly, never fabricate results, never half-install. Manual install
later: clone the repo and run its installer once (see the repo's
INSTALLATION.md).
