# Contributing to Warrants

Thank you for helping refine the Warrants specification and tooling.

## Scope

- Schema and protocol changes happen in `spec/v0.3/SPEC.md` (or future versioned spec directories) alongside updates to `schema/v0/warrant.schema.json`, `fixtures/`, and `reference/python/`.
- v0 changes must stay **backward- and forward-compatible**: unknown optional fields remain ignored by readers (§3.8), and `version: "v0"` semantics remain flat and non-blocking.
- Run the reference test suite before opening a PR:

```bash
python -m unittest discover -s reference/python -v
```

## Developer Certificate of Origin (DCO)

By submitting a pull request, you certify that your contribution is original or properly licensed for inclusion under the **Apache-2.0** license (`LICENSE`). Sign commits with:

```bash
git commit -s -m "..."
```
