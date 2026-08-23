# Domain-structure laws

Each runtime package owns one coherent platform responsibility. Identity,
authorization, transport, persistence, jobs, audit, and testing authorities
remain distinct even when a phase temporarily composes them through a facade.

Consumer-owned business domains enter as named siblings in the consumer
project. CleanForce does not prescribe application-specific business scope or
taxonomy.

Installable-package and repository crossings are enforced mechanically.
Internal capability ownership is reviewed against its real dependency direction;
it is not approximated by a blanket ban on sibling-module imports. These laws do
not mandate a particular cross-domain reference style or a fixed set of arbitrary
file/function budgets.
