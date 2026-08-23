# Direct architecture enforcement

Architecture rules are ordinary repository rules. Each rule has one readable
authority, one implementation, and a visible place in the canonical local and
CI commands. Reviewers inspect the resolved configuration and command wiring as
part of reviewing the implementation.

Static repository policy belongs in the direct scripts invoked by
`scripts/check_platform.py`; it is not shipped as dormant runtime compiler
machinery. Internal capability placement remains a review concern unless a
stable crossing is deliberately promoted into one of those direct gates.

Custom analyzers receive a small direct test with a valid example and one
representative invalid example. Runtime and security promises receive tests at
their real behavior boundary. Regression tests are added when they directly
protect a plausible recurrence.

Do not build a certification system around that evidence. CleanForce does not
use an enforcement matrix, per-family proof manifests, evidence receipts,
proof ledgers, certification issuers, mutation batteries for test machinery,
or tests whose only purpose is to prove that another test would fail. Test
adequacy is a code-review judgment owned by the independent QA reviewers.

The release gates are Ruff, configured type checking, package/public-facade
boundaries, product neutrality, the 400-line handwritten executable-source
limit, Django checks, migration drift, direct contract tests, declared
generated-artifact drift, distribution inspection, and one clean external
consumer installation. Function size, argument count, and timing observations
remain advisory unless a later specification ties a threshold to a real user
or operator guarantee.
