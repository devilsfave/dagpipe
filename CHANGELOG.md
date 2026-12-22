# Changelog

## 0.2.4 (maintenance candidate)

- Harden filesystem checkpoints with atomic writes and safe node identifiers;
  reject duplicate nodes and initial-state collisions.
- Rebuild stale or inconsistent checkpoint graphs before restoring downstream
  results. Preserve filesystem manual overrides when rebuilding.
- Harden corrupt model cache handling and retain stale status after failed refresh.
- Use Groq's current recommended GPT-OSS defaults in the library, generator,
  actor configurations, examples, and tests. Legacy model access can be configured
  explicitly where supported by the provider.
- Ship a local stdio MCP command, configurable model, and isolated ZIP output.
- Synchronize the vendored actor checkpoint and registry modules.
- Repair CI dependency auditing and test-result uploads; replace the broken,
  credential-dependent prompt check with offline generator regression tests.
- Add regression coverage including an actual MCP stdio handshake.

Live provider generation and hosted actor deployment require separate
credentialed smoke tests; offline tests do not prove model output quality.
