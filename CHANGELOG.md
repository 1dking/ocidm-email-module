# Changelog

All notable changes to the OCIDM Email Module are recorded here. Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Version numbers follow SemVer.

## [Unreleased]

### In progress
- Initial extraction from OSM source (`accountant.ocidm.io`)
- v0.1.0 release pending verification gate completion

---

## [0.1.0] — TBD

Initial extraction. Pending sub-steps 2-5 of the extraction plan.

### Provenance
- Source: OSM production code, May 17, 2026
- OSM commits: 3180bb5 (Tier 1A-1D), 4bd2bb3 (Tier 2 overrides), 0eea530 (Tier 3 welcome)
- Extraction performed by: CORE harness (Claude Opus 4.7)
- Spec faithfulness decisions (vs Part 1 idealized spec):
  - `email_send_log` table → **deferred to v1.1**; v0.1.0 documents OSM's structured app-level logging pattern as the v1 substitute (Ambiguity A.1, option γ)
  - `notification_events` table → **both patterns documented**; consumer chooses (Ambiguity A.2, option γ)
  - `password_changed` template → **authored fresh** in module (Ambiguity A.3, option β)
  - Frontend component extraction (PlaceholderChip, EmailTemplatePreview) → **deferred to first Next.js port** (out of scope for FastAPI reference)
