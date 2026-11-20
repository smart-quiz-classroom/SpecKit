# Requirements Quality Checklist: Smart Quiz Classroom MVP

**Purpose**: Review whether assignment, role, activity, Guided Notes, scoring, data, diagram, and verification requirements are complete, clear, consistent, and objectively assessable.
**Created**: 2026-11-20
**Feature**: [spec.md](../spec.md)

**Note**: This custom checklist is a reviewer-owned requirements-quality artifact. It evaluates the written requirements, not implementation behavior.
**Review Ownership**: Mark an item `[x]` only when a reviewer determines its requirements-quality criterion is satisfied.
**Marker Semantics**: `[x]` means the written requirement is adequate; it does not mean the feature is implemented or complete.

## Assignment and Core Requirements

- [ ] CHK001 Are the MVP objective, local classroom context, included capabilities, and excluded optional analytics stated in a way that separates in-scope from out-of-scope work? [Completeness, Spec : Scope Boundary]
- [ ] CHK002 Are all required Teacher and Student capabilities represented by functional requirements and linked to user scenarios or success criteria? [Traceability, Spec : FR-001 - FR-012]
- [ ] CHK003 Is the meaning of "local classroom simulation" defined sufficiently to distinguish same-device, local-host, and classroom-LAN use? [Ambiguity, Spec : Assumptions; Plan : Technical Context]

## Roles and Permissions

- [ ] CHK004 Are Teacher and Student capabilities enumerated separately, with an explicit permission outcome for every activity, submission, monitoring, result, and export operation? [Completeness, Spec : FR-001, FR-004 - FR-005, FR-011 - FR-012]
- [ ] CHK005 Are permissions for users who belong to multiple teams or activities, and access to out-of-scope activities, defined or explicitly deferred? [Coverage, Spec : Deferred role permissions; Data Model]

## Guided Notes Import and Export

- [ ] CHK006 Are the two supplied workbook layouts described by observable structural traits, including six prompt regions in each sample, four numbered sections in the grouped sample, merged answer regions, and adjacent answer cells? [Completeness, Spec : FR-002 - FR-003, FR-017 - FR-018, FR-023 - FR-024]
- [ ] CHK007 Is the definition of a "question" and imported question count reconciled with six prompt regions versus four numbered sections in the grouped sample? [Ambiguity, Conflict, Spec : FR-003, FR-023, Deferred Guided Notes grouping]
- [ ] CHK008 Are import source type, export destination behavior (overwrite or copy), and failure handling for unrecognized or unsafe layouts specified or marked as approval gates? [Completeness, Spec : Guided Notes Sample Inspection, Deferred Guided Notes source; Plan : Human Approval]
- [ ] CHK009 Are the allowed answer targets and preservation criteria specific enough to determine that only corresponding blank cells change while worksheet name, values, markers, merges, formatting, dimensions, and spacer rows remain unchanged? [Measurability, Spec : FR-017 - FR-018, FR-024; SC-007]
- [ ] CHK010 Are layout variation and safe handling of missing labels, unexpected prompt counts, nonblank targets, or unsupported workbook features addressed? [Edge Case Coverage, Spec : Edge Cases, FR-018, FR-024]

## Synchronization and Group Submission

- [ ] CHK011 Is "synchronized activity state" defined with measurable state/current-question propagation behavior, including a required maximum delay or an explicit statement that the target remains undecided? [Clarity, Measurability, Spec : FR-010, SC-003; Plan : Technical Context]
- [ ] CHK012 Are the authoritative activity-state source, valid lifecycle transitions, question advancement rules, and disconnected-client recovery requirements defined or explicitly deferred? [Completeness, Spec : FR-004, FR-010, Deferred state recovery]
- [ ] CHK013 Is the group submission identity defined, including how the server determines the team and whether team membership is activity-specific? [Clarity, Dependency, Spec : FR-005 - FR-006, Deferred team membership]
- [ ] CHK014 Is "one submission per group per question" unambiguous about what counts as an accepted submission, retries, failed requests, and paired sub-items? [Clarity, Edge Case Coverage, Spec : FR-006, Deferred Guided Notes grouping]
- [ ] CHK015 Is the server receipt-time rule defined consistently for timestamp precision, timezone/storage representation, and the boundary case where submission races with activity end? [Consistency, Edge Case Coverage, Spec : FR-007, Deferred activity-end race]
- [ ] CHK016 Are pre-end student visibility restrictions distinguished from Teacher monitoring and post-end results, including which answer, timestamp, correctness, rank, and score fields are visible to each role? [Completeness, Clarity, Spec : FR-011 - FR-012; SC-004]

## Correctness, Rankings, and Scores

- [ ] CHK017 Does the specification identify who supplies each reference answer and when it becomes fixed, without requiring per-answer Teacher confirmation? [Clarity, Spec : FR-009, FR-016]
- [ ] CHK018 Are answer comparison rules (normalization, accepted variants, and invalid/uncomparable responses) defined, or clearly marked as unresolved with dependent behavior gated? [Ambiguity, Spec : FR-009, Edge Cases, Deferred answer matching]
- [ ] CHK019 Are speed and correctness rankings, points, and stored totals described as separate per-question outputs, with incorrect-answer eligibility stated for each ranking? [Consistency, Completeness, Spec : FR-009, FR-013 - FR-016]
- [ ] CHK020 Is the treatment of ties in both rankings defined consistently with the 3/2/1 point rule, millisecond simultaneity rule, and the 1st, 1st, 3rd example, or are tied-point effects explicitly deferred pending approval? [Conflict, Ambiguity, Spec: FR-014-FR-015, Deferred tied ranking points]
- [ ] CHK021 Is cross-question score aggregation or the absence of an overall activity ranking stated, so readers can distinguish per-question points from final totals? [Gap, Spec : FR-013 - FR-015, Deferred cross-question aggregation]

## Database and Data Integrity

- [ ] CHK022 Are all seven initially agreed logical table categories preserved by name, with Activity and Team represented as explicit additions rather than silently substituted categories? [Consistency, Spec : FR-019 - FR-020]
- [ ] CHK023 Are the account-team and activity-question relationships, cardinalities, uniqueness scope, and membership lifecycle either specified or clearly identified as physical-schema decisions requiring approval? [Completeness, Spec : FR-021 - FR-022, Deferred physical schema]
- [ ] CHK024 Is the distinction between logical table categories and physical database tables explicit, including the proposed membership relationship and any framework-generated authentication/session tables? [Clarity, Assumption, Spec : Initial Data Categories and Proposed Additions; Plan : Human Approval]
- [ ] CHK025 Are timestamp authority, duplicate-submission integrity, and reproducible ranking/scoring requirements tied to observable acceptance criteria without prematurely prescribing an unapproved schema? [Measurability, Spec : FR-006 - FR-007, FR-013 - FR-015; SC-002, SC-006]

## PlantUML Diagrams and Verification Requirements

- [ ] CHK026 Do the component, class, and sequence diagram requirements collectively cover every specified module, role boundary, key entity/relationship, activity transition, submission, privacy rule, ranking, and Guided Notes import/export interaction? [Coverage, Gap, Plan : Constitution Check; Diagram Requirement]
- [ ] CHK027 Are PlantUML source files and generated PNG deliverables, their required paths, and the specification-versus-planning role of each diagram stated consistently? [Completeness, Consistency, Plan : Constitution Check; Diagram Requirement]
- [ ] CHK028 Are automated verification requirements traceable to each critical rule, including permissions, group isolation, duplicate submissions, timestamps, correctness, ties, scoring, and both Guided Notes layouts? [Traceability, Completeness, Spec : User Scenarios & Testing; Plan : Testing]
- [ ] CHK029 Are human verification responsibilities and the evidence needed before declaring completion defined separately from automated test evidence? [Clarity, Measurability, Plan : Constitution Check; Quickstart : Validation Scenarios]
- [ ] CHK030 Are unresolved decisions and contradictions captured in one discoverable list with an owner or approval point before dependent requirements are treated as implementation-ready? [Governance, Gap, Spec : Unresolved Decisions; Plan : Human Approval]

## Notes

- All items are intentionally unchecked; no requirements-quality review has been recorded by this checklist.
- Mark items `[x]` only after reviewer assessment of the written requirements.
- `$speckit-implement` reads checklist checkbox state as a gate and must not modify markers.
- `checklists/requirements.md` is a separate built-in checklist maintained by `$speckit-specify` and `$speckit-clarify`.
- Findings should identify the requirement text or decision needed; do not use this checklist as an implementation test plan.


