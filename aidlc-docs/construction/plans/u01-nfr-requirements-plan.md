# U01 NFR Requirements plan

[Approved functional model](../u01/functional-design/business-logic-model.md) · [Inception NFRs](../../inception/requirements/requirements.md)

- [x] Reload Inception NFR-01 through NFR-06, the local technology baseline and the approved functional design.
- [x] Set the response budget for the local classroom workload.
- [x] Specify measurable verification of correctness, privacy, evidence, degraded mode, interaction and reproducibility. Identify the stack, the model and the framework for Partial property-based testing.
- [ ] Request team review of the NFR requirements and stack before NFR Design.

### Q1 · Waiting for a result during the classroom demo

For a warm single-user laptop using the included synthetic term, which response budget should the build target? Include all local API processing. Measure catalog and model requests separately; one student's laptop runs one API process. Offline demo mode and permission for paid usage are already covered in Inception.

A) Optimize for live classroom interaction: local edit previews within 1 second and the initial local fixture recommendation within 3 seconds. Set a 15-second total deadline per external operation before exposing a retry or explicitly labeled fallback. Never silently switch the selected term. Report actual elapsed measurements during Build and Test.

B) Allow more search time on the same fixture: previews within 2 seconds, the initial recommendation within 8 seconds and an external operation within 30 seconds. Preserve the same fallback and accuracy guarantees.

X) Other (give targets for preview, fixture planning and an external operation).

[Answer]: B — The team chose up to 2 seconds for a local preview, 8 seconds for a local fixture recommendation and 30 seconds total for an external operation.
