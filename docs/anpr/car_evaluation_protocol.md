# Own evaluation set

This protocol was replaced in task A8a:

- [collection_kit.md](collection_kit.md): consent, the sheet, labelling and checks.
- [evaluation_protocol.md](evaluation_protocol.md): scoring, independence and stopping rules.

After the pipeline and policy are frozen and the run is approved (H6):

```bash
.venv/bin/python scripts/car_eval.py evaluate --set cal --manifest data/raw/car_eval_v1/manifest_hashed.csv --images data/raw/car_eval_v1/images --frozen-pipeline-confirmed --output outputs/anpr/car_eval_cal.json
```

The report has no plate strings. A details file with strings is written beside it under
`outputs/` for local review only.
