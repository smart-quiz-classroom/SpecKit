<!--
Sync Impact Report
Version change: unratified scaffold -> 1.0.0
Modified principles: scaffold placeholders -> I. Design-First PlantUML; II. Security and Dynamic Parsing; III. Quality and Testing
Added sections: Technology and Architecture; Development Workflow
Removed sections: none; replaced unused scaffold slots with the three principles requested
Follow-up TODOs: none
-->
# NCU SE6005 Smart Quiz Classroom Constitution

## Core Principles

### I. Design-First PlantUML

During `$speckit-specify`, create Component, Class, and Sequence diagrams in
PlantUML syntax and save their `.puml` sources in `./diagrams/`. Convert all
PlantUML sources to PNG files in the same directory with the PlantUML CLI:
`java -jar plantuml.jar "./diagrams/*.puml"`. During `$speckit-plan`, use these
diagrams as the primary architecture and component reference. After code
generation in `$speckit-implement`, verify that the implementation matches the
approved diagrams. Update and regenerate diagrams when an approved design
change makes them inaccurate.

### II. Security and Dynamic Parsing

Never hardcode or expose passwords, API keys, or other sensitive data in source,
documentation, or the Git repository. Read secrets from environment variables.
Guided Notes import and export MUST discover worksheet structure dynamically;
static cell coordinates such as `C19` MUST NOT be used. Parsing MUST support
different Guided Notes layouts and preserve the original worksheet structure
when writing winning answers. Enforce Teacher and Student permissions on the
server and validate user input before processing it.

### III. Quality and Testing

Every feature MUST include input validation and clear error messages. Every
feature MUST have automated tests for normal and edge cases using Django's test
framework, run with `python manage.py test`. Record the test command and actual
results after each verification run. Do not claim a feature is complete without
test evidence. AI-generated implementation also requires human verification.
Business rules, activity state, and submission timestamps MUST remain
server-authoritative. Keep business logic, data access, and user interface
responsibilities separated in a modular architecture.

## Technology and Architecture

This is the NCU SE6005 university course project Smart Quiz Classroom. The
project builds a local classroom group-based quiz and buzzer system. The
required stack is Python 3.11, Django, `uv`, and SQLite. The application is
intended to run locally. Keep the design modular and avoid unnecessary
complexity while allowing future functions to be added without rewriting core
behavior.

## Development Workflow

Use Git branches and Pull Requests for collaboration. Keep the specification,
plan, tasks, diagrams, implementation, and verification records synchronized.
Do not introduce unapproved changes to confirmed requirements or team
decisions. Record unresolved requirements explicitly. During review, check
that approved requirements and diagrams remain aligned with the implementation.

## Governance

This constitution governs project specifications, plans, tasks, and
implementation. Amendments require an explicit project-team decision and must
be recorded in this file. Increment the version using semantic versioning:
MAJOR for incompatible governance changes, MINOR for new or materially expanded
principles, and PATCH for clarifications or non-semantic wording changes.
Reviewers MUST check applicable principles at specification, planning,
implementation, and verification reviews. Any exception requires a documented
team approval; an exception does not silently change this constitution.

**Version**: 1.0.0 | **Ratified**: 2026-11-20 | **Last Amended**: 2026-11-20

