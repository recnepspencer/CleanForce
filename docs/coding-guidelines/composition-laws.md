# Composition laws

Composition laws protect replaceable ownership and future insertion. They are
architecture signals, not arbitrary product requirements.

- Runtime responsibilities live under `backend_platform` or
  `cleanforce_identity`; consumer composition lives under the example or the
  installing project.
- Public facades expose composition boundaries. Runtime packages do not import
  repository judges, test fixtures, CI files, or consumer settings.
- The package gate protects installable-package and repository boundaries. Internal
  capability placement and dependency direction remain review concerns until a
  stable crossing can be enforced without forbidding legitimate composition.
- Every handwritten executable source file is limited to 400 physical lines.
  An oversized copied file may exist while the platform is being assembled,
  but `full`, `release`, acceptance, and publication must reject it.
- Function size, argument count, and elapsed-time targets are review signals,
  not hard gates. Promote one only when a concrete platform guarantee requires
  it and the specification names that guarantee.
- Do not create exception ledgers or proof-debt manifests around these rules.
  Record a genuinely necessary temporary compromise in the active task or
  specification and remove it before release when it violates a release gate.
