# Contributing to rhosocial-activerecord

`rhosocial-activerecord` is maintained by the rhosocial team. We welcome
well-scoped reports and design discussions, but **we do not accept external pull
requests** — neither code nor documentation. The codebase is maintained
internally so that the core library, the nine official backends, and the shared
testsuite can evolve as one controlled system.

Pull request creation is restricted by GitHub to repository collaborators
(`pull_request_creation_policy: collaborators_only`). Forking remains allowed
under the Apache License 2.0.

## Discussions first

Most reports start in
[GitHub Discussions](https://github.com/rhosocial/python-activerecord/discussions),
not in the issue tracker. Use Discussions to:

- ask whether a behavior is a defect, and get help reproducing it;
- propose a feature, a new database backend, or a shared test case;
- ask a usage question.

A maintainer moves a discussion into an issue when the item is confirmed and
actionable, or asks you to open an issue. Issues are working items, not a
general-purpose inbox. If an issue is opened too early, it may be converted back
to a discussion.

## Where to go

| You want to... | Where |
|---|---|
| Report a suspected defect, or get help confirming one | Start a **Help Debugging** discussion. |
| Report a confirmed, reproducible defect | Open a **Bug Report** in the repository that owns the component. See [ISSUES.md](ISSUES.md). |
| Propose a feature | Start an **Ideas & Feedback** discussion. |
| Request support for a new database backend | Start an **Ideas & Feedback** discussion. |
| Propose a new or adjusted test case | Start a discussion in [`python-activerecord-testsuite`](https://github.com/rhosocial/python-activerecord-testsuite/discussions). |
| Report a security vulnerability | Follow [SECURITY.md](SECURITY.md). Do **not** open a public issue or discussion. |
| Ask a usage question | Use the matching **Help** discussion category. |

The full scope, routing rules, and out-of-scope list are in
[ISSUES.md](ISSUES.md). Please read it before opening an issue.

All participation in this project is governed by the
[Code of Conduct](CODE_OF_CONDUCT.md).

## Pull requests

- External pull requests are not accepted. GitHub will not let an account
  without write access create one.
- We do not review, merge, or endorse third-party forks. You are free to fork
  and modify the code under the Apache License 2.0, but a fork is an independent
  project.
- Do not publish a fork under the `rhosocial-activerecord*` package names, and
  do not use the rhosocial name or logo in a way that suggests endorsement.
- Code or patches pasted into an issue or discussion are treated as suggestions,
  not as contributions intended for inclusion.
- Members of the rhosocial organization with write access to the repository
  follow the normal internal branch/PR workflow. See
  [`.claude/version_control.md`](.claude/version_control.md) and
  [`.claude/testing.md`](.claude/testing.md).

## Before you open an issue

1. Confirm the item is actionable: a reproducible defect, an accepted feature,
   an accepted test case, or an accepted backend evaluation.
2. Search existing issues and discussions first.
3. Reproduce on the latest release or the current release branch.
4. Provide a minimal, self-contained reproduction.
5. Include the versions listed in the template.
6. Link the discussion where the item was confirmed, or write
   `maintainer-created` if a maintainer asked you to file it directly.
7. Remove credentials, tokens, and other secrets.
8. Use English, or include an English translation.

## What happens after you file

Issues are triaged on a best-effort basis. We may ask for more information,
transfer the issue to the correct repository, convert it back to a discussion,
or close it as out of scope. We do not commit to a response time, and opening an
issue does not guarantee that a change will be made.

## Security

Please report security vulnerabilities privately through the repository's
**Security** tab. See [SECURITY.md](SECURITY.md) for details. Never include
exploit details in a public issue or discussion.

## Supporting the project

- Star the repository and share it with others.
- Report reproducible defects and well-scoped feature requests.
- Sponsor the project through
  [GitHub Sponsors](https://github.com/sponsors/rhosocial) or
  [Open Collective](https://opencollective.com/rhosocial-activerecord).

Thank you for respecting the project's contribution model.
