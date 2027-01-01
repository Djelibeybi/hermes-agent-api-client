# CHANGELOG

<!-- version list -->

## v0.6.0 (2027-01-01)

### Features

- **client**: Expose the full approval request
  ([`aecd68b`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/aecd68bc34f91d474eee8ca95929ea1f30f8da0b))


## v0.5.1 (2026-12-31)

### Bug Fixes

- **deps**: Upgrade certifi and refresh the locked packages
  ([`70a9798`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/70a97988505faa9ec7a59e7ae4e004b8a86111d2))

### Continuous Integration

- Upgrade the pinned GitHub Actions
  ([`b3efedf`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/b3efedf3b35455d527e788660b3715a8f23c3fea))


## v0.5.0 (2026-12-31)

### Bug Fixes

- **client**: Ignore injected client auth when answering approvals
  ([`972deb9`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/972deb97d97eb25e5e3b4a52ae92b4a72a0f8bbe))

### Build System

- Emit pax-format source distributions
  ([`8cb743f`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/8cb743f9692cb4f0a23119ad342941d9226dd188))

### Features

- **client**: Add toolset discovery and tool approvals
  ([`a6f44fe`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/a6f44fe264ac4bb591a5c546701e65bf03f52679))


## v0.4.0 (2026-12-31)

### Documentation

- **stream**: Note that the DONE marker is reserved
  ([`016a298`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/016a29892e7b183707d456dbd6ad39115fc52b91))

### Features

- **stream**: Support the Hermes v1.1.2 chat stream
  ([`3b90307`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/3b90307f5837c7497e8a206cba608cf07b01f7df))

### Refactoring

- **03**: Verify session header safety with characterisation tests
  ([`c78cba6`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/c78cba6f579f2e579215dc0d03cdfb9d0f6cd7f7))


## v0.3.3 (2026-10-20)

### Bug Fixes

- **deps**: Upgrade urllib3 to 2.8.0 to clear security advisories
  ([#10](https://github.com/Djelibeybi/hermes-agent-api-client/pull/10),
  [`386f56d`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/386f56da17fe5b8336fd8b042468e393f5b7f79d))

### Testing

- Build package fixtures into an isolated directory
  ([#10](https://github.com/Djelibeybi/hermes-agent-api-client/pull/10),
  [`386f56d`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/386f56da17fe5b8336fd8b042468e393f5b7f79d))


## v0.3.2 (2026-10-20)

### Bug Fixes

- **deps**: Clear GitPython advisories and unpin python-semantic-release
  ([#9](https://github.com/Djelibeybi/hermes-agent-api-client/pull/9),
  [`76574a3`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/76574a306bdb21e5e9488a509d650b8aaa7b61e5))

- **deps**: Upgrade GitPython to 3.2.1 to clear security advisories
  ([#9](https://github.com/Djelibeybi/hermes-agent-api-client/pull/9),
  [`76574a3`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/76574a306bdb21e5e9488a509d650b8aaa7b61e5))

### Chores

- Switch GSD config to Claude runtime and ignore .claude/
  ([`968143f`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/968143f39ac747914c377675228ba16e0691ced3))

- **deps**: Unpin python-semantic-release and upgrade to 10.7.0
  ([#9](https://github.com/Djelibeybi/hermes-agent-api-client/pull/9),
  [`76574a3`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/76574a306bdb21e5e9488a509d650b8aaa7b61e5))


## v0.3.1 (2026-07-17)

### Bug Fixes

- Address conversation contract review
  ([#7](https://github.com/Djelibeybi/hermes-agent-api-client/pull/7),
  [`8843cfc`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/8843cfc700b76c7e9dad6928008b4095ddffbb49))

- Complete conversation contract
  ([#7](https://github.com/Djelibeybi/hermes-agent-api-client/pull/7),
  [`8843cfc`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/8843cfc700b76c7e9dad6928008b4095ddffbb49))

- Finalize session-scoped conversation contract
  ([#7](https://github.com/Djelibeybi/hermes-agent-api-client/pull/7),
  [`8843cfc`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/8843cfc700b76c7e9dad6928008b4095ddffbb49))


## v0.3.0 (2026-07-17)

### Bug Fixes

- Classify oversized capability JSON as a protocol failure
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- Close duplicate-member smuggling and realign the provenance gate
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- Confine duplicate-member refusal to approved read paths
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Close malformed JSON input boundaries
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Close recursive JSON error boundary
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Make provenance validation exception-total
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

### Build System

- Drop the uv version pin from CI
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

### Chores

- Archive v0.1.0 milestone files
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- Prune the inherited Home Assistant gitignore
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- Remove archived v0.1.0 phase workspace
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- Update GSD config and store conversation contract
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

### Documentation

- Align v0.3.0 milestone state narrative
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- Complete project research ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- Create milestone v0.3.0 roadmap (3 phases)
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- Cross-AI review for phase 2 ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- Define milestone v0.3.0 requirements
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- Start milestone v0.3.0 Conversation Contract
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Add code review report
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Capture phase context ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Create phase gap closure plan
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Create phase plan ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Create provenance hardening gap plan
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Map conversation event patterns
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Refresh canonical verification after signed rebase
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Refresh task hashes after signoff rebase
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Research conversation event contract
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Revise phase plan from reviews
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Ship phase 02 — PR #5 ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Update code review report
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-01**: Complete strict conversation event vocabulary plan
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-02**: Complete immutable conversation evidence plan
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-03**: Complete pair-aware correlated tool decoding plan
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-04**: Complete total safe terminal metadata plan
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-05**: Complete release-bound provenance integrity plan
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Complete provenance trust-boundary closure plan
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Record malformed input boundary closure
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Record provenance totality closure
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Record recursive JSON boundary closure
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **phase-02**: Add security threat verification
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **phase-02**: Align transition state for phase 3
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **phase-02**: Complete phase execution
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **phase-02**: Evolve PROJECT.md after phase completion
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **phase-02**: Update Nyquist validation strategy
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **phase-2**: Add validation strategy
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **state**: Record phase 2 context session
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

### Features

- **02-01**: Implement strict conversation event vocabulary
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-03**: Implement duplicate-aware tool decoding
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-04**: Implement total terminal metadata contract
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-05**: Bind provenance to validated evidence
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Close provenance trust boundaries
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

### Refactoring

- Verify fixture provenance offline, without shelling out to git
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

### Testing

- Restore the provenance gates the offline rewrite dropped
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02**: Complete UAT - 24 passed, 0 issues
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-01**: Define conversation event vocabulary contract
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-02**: Freeze correlated tool evidence
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-02**: Freeze terminal contract evidence
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-03**: Cover approved chat duplicate paths
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-03**: Define duplicate-aware tool decoding contract
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-04**: Define total terminal metadata contract
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-05**: Expose provenance trust defects
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Cover recursive provenance JSON failures
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Expose malformed JSON boundary escapes
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Expose provenance boundary gaps
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))

- **02-06**: Expose remaining provenance exception escapes
  ([#5](https://github.com/Djelibeybi/hermes-agent-api-client/pull/5),
  [`354920e`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/354920e7b0dc9fecf25d2fee3e8a5f3b1081e359))


## v0.2.1 (2026-07-16)

### Bug Fixes

- Harden repository build hygiene
  ([#4](https://github.com/Djelibeybi/hermes-agent-api-client/pull/4),
  [`da88f8d`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/da88f8dee707a7be9b907efd5b46075108a0f3c0))

### Testing

- Isolate repository ignore verification
  ([#4](https://github.com/Djelibeybi/hermes-agent-api-client/pull/4),
  [`da88f8d`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/da88f8dee707a7be9b907efd5b46075108a0f3c0))


## v0.2.0 (2026-07-16)

### Bug Fixes

- Include lockfile in release commit
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

- Sanitize capability discriminator comparison
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

- Support capability mapping semantics
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

### Chores

- Complete basedpyright migration
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

- Update .gitignore ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

- **ci**: Switch to using my PSR Release Bot
  ([#3](https://github.com/Djelibeybi/hermes-agent-api-client/pull/3),
  [`fa245fe`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa245fecfa8c1d35e5613d8229f632ff669f50c4))

### Continuous Integration

- Enforce quality gates with prek
  ([`d9c4fa0`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/d9c4fa0f3ced662d220cc901b349bea22aec1125))

- Keep prek local to commits
  ([`cd0cbca`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/cd0cbcaff3d0df53cd27cda5ce8774dc1ec27c22))

### Documentation

- Address GSD baseline review feedback
  ([#1](https://github.com/Djelibeybi/hermes-agent-api-client/pull/1),
  [`57a5e05`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/57a5e05847e320c657593d66637a662c84c01e4d))

- Clarify prek hook installation
  ([`910c766`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/910c766afb924ec4f4b0e2c0ec1e620ad8bdae12))

- Correct imported GSD baseline ([#1](https://github.com/Djelibeybi/hermes-agent-api-client/pull/1),
  [`57a5e05`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/57a5e05847e320c657593d66637a662c84c01e4d))

- Design capability identity contract
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

- Document capability identity contract
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

- Import v0.1.0 GSD baseline ([#1](https://github.com/Djelibeybi/hermes-agent-api-client/pull/1),
  [`57a5e05`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/57a5e05847e320c657593d66637a662c84c01e4d))

- Import v0.1.0 GSD milestone ([#1](https://github.com/Djelibeybi/hermes-agent-api-client/pull/1),
  [`57a5e05`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/57a5e05847e320c657593d66637a662c84c01e4d))

- Initialise GSD project baseline
  ([#1](https://github.com/Djelibeybi/hermes-agent-api-client/pull/1),
  [`57a5e05`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/57a5e05847e320c657593d66637a662c84c01e4d))

- Normalize design metadata spacing
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

- Plan GSD baseline import ([#1](https://github.com/Djelibeybi/hermes-agent-api-client/pull/1),
  [`57a5e05`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/57a5e05847e320c657593d66637a662c84c01e4d))

### Features

- Classify Hermes capability failures
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

- Export capability failure taxonomy
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

- Expose advertised Hermes model
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

- Extend Hermes capability identity contract
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

- Propagate typed capability failures
  ([#2](https://github.com/Djelibeybi/hermes-agent-api-client/pull/2),
  [`fa030ce`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/fa030ce39cc44b0f35957817297bda659bff31d6))

### Testing

- Run coverage through pytest-cov
  ([`2aaad82`](https://github.com/Djelibeybi/hermes-agent-api-client/commit/2aaad8209fd093fd08e18eecc1eb517a6dc38801))


## Unreleased

- Added the immutable `HermesCapabilities.model` field with strict 1-255
  character validation.
- Added package-root `HermesIdentityError` and `HermesCapabilityError`
  subclasses for deterministic capability-probe classification.

## v0.1.0 (2026-07-14)

- Initial Release
