# Issue Policy

This document defines what can be reported in `python-activerecord` and where.
The same policy applies across the rhosocial-activerecord series; each
repository carries its own copy with repository-specific routing.

## Discussions first

The issue tracker is for confirmed, actionable work. Start with
[Discussions](https://github.com/rhosocial/python-activerecord/discussions):

- suspected defects and debugging help → **Help Debugging**;
- feature ideas, new backend suggestions, and test-case proposals →
  **Ideas & Feedback**;
- usage questions → the matching **Help** category.

A maintainer converts a discussion into an issue when the item is confirmed and
in scope, or asks the reporter to open one with the matching form. An issue that
turns out to be premature may be converted back to a discussion. Security
reports never go through Discussions.

## Accepted categories

| Category | Starts in | Becomes an issue when |
|---|---|---|
| Defect | **Help Debugging** discussion if suspected; **Bug Report** directly if already reproducible | reproduced and in scope |
| Feature request | **Ideas & Feedback** discussion | accepted for design |
| New backend request | **Ideas & Feedback** discussion | accepted for evaluation |
| Test case request | testsuite Discussions | accepted, with a 10/10 matrix |
| Security vulnerability | private advisory | never public |

## 1. Known defects

A defect is a reproducible behavior that contradicts documented or expected
behavior in a supported release. If you can reproduce it on the latest release
and provide a minimal reproduction, open a **Bug Report** directly. If you are
not sure whether it is a defect, or need help reproducing it, start a
**Help Debugging** discussion instead.

Good reports include:

- the affected component and version;
- Python, database, and driver versions;
- a minimal, self-contained reproduction (model, schema, data, query);
- expected and actual behavior;
- the full traceback and, when relevant, the generated SQL;
- whether the behavior is a regression, and in which version it last worked.

Report a defect in the repository that owns the component:

- core library, built-in SQLite, cross-backend behavior, documentation →
  this repository;
- a specific external backend (MySQL, PostgreSQL, MariaDB, SQL Server, Oracle,
  Snowflake, ClickHouse, BigQuery, Firebird) → that backend's repository;
- testsuite package, plugin, or harness → `python-activerecord-testsuite`.

Do not use the public issue tracker or Discussions for security
vulnerabilities.

## 2. Feature requests

Start an **Ideas & Feedback** discussion. A maintainer asks you to open a
**Feature Request** when the proposal is accepted for design. Include:

- the problem and the use case;
- the proposed API, including both synchronous and asynchronous forms where
  applicable;
- alternatives you considered;
- which backends should support it;
- whether it can be delivered in a backward-compatible release.

Backend-specific features belong in the corresponding backend repository. A
request for a new database backend belongs in the **New Backend Request**
category below, not in a feature request.

## 3. New backend requests

Start an **Ideas & Feedback** discussion. If the proposal is accepted for
evaluation, a maintainer opens a **New Backend Request** issue (or asks you to),
and the structured details are filled in there. Adding a backend is a
multi-release project, not a configuration switch, and a request is not a
commitment to implement it.

Please include:

- database name and version;
- Python driver package and version, and its maturity and license;
- links to the database's SQL/dialect documentation;
- test environment availability: Docker image, CI service, credentials, cost,
  and whether maintainers can obtain access;
- the user demand and the workload it unlocks;
- the intended scope: full backend protocol (connection, transactions, DDL,
  expressions, type adapters, named expressions, migration, CLI) or a subset;
- who will maintain or sponsor the backend.

Evaluation considers driver maturity, testability, dialect distance from the
existing protocol, maintenance cost, and long-term demand. We may decline or
defer a request. We do not accept external backend code; if a backend is built,
it is built and maintained by the rhosocial team.

See [`.claude/backend_development.md`](.claude/backend_development.md) for the
implementation surface.

## 4. Test case requests

Test case requests start in
[`python-activerecord-testsuite` Discussions](https://github.com/rhosocial/python-activerecord-testsuite/discussions)
and are accepted as issues only after a maintainer confirms them. The testsuite
is the shared contract consumed by ten backend implementations:

SQLite (built into the core), MySQL, PostgreSQL, MariaDB, SQL Server, Oracle,
Snowflake, ClickHouse, BigQuery, and Firebird.

A new or adjusted test must pass on **all ten** backends. It must not use
`pytest.skip`, capability-based skip mechanisms, or `xfail`. If a behavior is
specific to one backend or a subset of backends, it does not belong in the
testsuite; test it in that backend's own test suite instead.

See the testsuite's `ISSUES.md` for the full test-case requirements and the
verification process.

## Out of scope

The issue tracker is not for:

- items that are still at the discussion stage — use Discussions;
- usage questions, installation help, or debugging your application;
- third-party integration problems;
- code review, consulting, or architecture advice for forks;
- pull requests, including documentation pull requests;
- security vulnerabilities (use [SECURITY.md](SECURITY.md));
- requests for other language ports (Go, Rust, TypeScript) — those are separate
  projects.

## Before you submit

1. Confirm the item is confirmed and actionable.
2. Search existing issues and discussions.
3. Reproduce on the latest release or the current release branch.
4. Use the matching issue form; blank issues are disabled.
5. Link the discussion where the item was confirmed, or write
   `maintainer-created`.
6. Remove credentials, tokens, and other secrets.
7. Use English, or include an English translation.

## Triage and outcomes

Issues are triaged on a best-effort basis. We may:

- ask for more information;
- transfer the issue to the repository that owns the component;
- convert it back to a discussion if it is not yet confirmed;
- close it as out of scope or as a duplicate.

There is no service-level agreement. Opening an issue does not guarantee that a
change will be made.

Closing an out-of-scope, duplicate, or unactionable issue is scope management,
not a Code of Conduct enforcement action. Conduct is governed separately by
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Templates

- [Bug Report](https://github.com/rhosocial/python-activerecord/issues/new?template=01-bug.yml)
- [Feature Request](https://github.com/rhosocial/python-activerecord/issues/new?template=02-feature.yml)
- [New Backend Request](https://github.com/rhosocial/python-activerecord/issues/new?template=03-new-backend.yml)
- [Test Case Request](https://github.com/rhosocial/python-activerecord-testsuite/issues/new?template=02-test-case.yml)
- [Help Debugging discussion](https://github.com/rhosocial/python-activerecord/discussions/new?category=help-debugging)
- [Ideas & Feedback discussion](https://github.com/rhosocial/python-activerecord/discussions/new?category=ideas-feedback)
