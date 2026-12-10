# IKE Tracker

Django app for tracking an IKE/IKZE investment portfolio imported from XTB. Full project documentation (in Polish) is in [doc/](doc/README.md).

- Before working on a page, read [doc/README.md](doc/README.md) and the page's file in `doc/pages/`. Calculation methods: [doc/architecture.md](doc/architecture.md). Style rules: [doc/design.md](doc/design.md). Next steps and known bugs: [doc/roadmap.md](doc/roadmap.md).
- When you change a page or feature, update its description in `doc/pages/` (and `doc/roadmap.md` if it closes or adds an item) in the same change.
- The "Ledger Night" design is settled: polish only, no new visual directions. Green = gain, red = loss, amber only for dividends; every change shown with ▲/▼ and a sign. No inline styles in templates.
- `data/` holds private XTB exports and must never be committed (the repository is public).
- Tests: `python manage.py test core`. Yahoo calls are mocked in tests.
- Pushing to `main` deploys to Render (`build.sh` runs `migrate`). Push only when the user asks.
- After changing a static file, bump its `?v=N` where the template includes it.
