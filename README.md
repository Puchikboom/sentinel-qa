# Sentinel QA

A composable offline release gate for static websites and WordPress-to-Astro migrations. Extends Daniela's independent Website QA Auditor with size budgets, regression baselines, CI-friendly JUnit reports and an HTML dashboard.

```mermaid
flowchart LR
    A[Built site] --> B[Static HTML checks]
    A --> C[File and total budgets]
    B --> D[Normalized findings]
    C --> D
    E[Optional baseline] --> F[Finding comparison]
    D --> F
    F --> G[JSON]
    F --> H[JUnit XML]
    F --> I[HTML report]
```

## Run

Python 3.10+; no third-party dependencies.

```bash
python sentinel.py fixtures/site --output report
python -m unittest discover -s tests -v
```

Open `report/index.html`. Integrate the CLI after your static build. Use a fresh output directory each run. To compare against a reviewed snapshot:

```bash
python sentinel.py ./dist --baseline previous/report.json --budgets budgets.example.json --output current
```

The exit code is 1 for new findings or an empty site, 0 if there are no new findings, and 2 for invalid input. Existing findings remain visible and are never silently removed. Baseline identity is path/rule/message; repeated findings use multiset comparison. Changed budget thresholds can change finding identity. The report XML can be ingested by CI tools that support JUnit.

## Scope

Offline HTML/link inspection and uncompressed file-size budgets, not measured Lighthouse/Core Web Vitals or an accessibility certification. No external link crawling, browser rendering, JavaScript checks, authentication or real network measurements. Run only on trusted build artifacts. Synthetic fixture and tests demonstrate the pipeline; no employer data. The static HTML checker is adapted from [Website QA Auditor](https://github.com/Puchikboom/website-qa-auditor).
