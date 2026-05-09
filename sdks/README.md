# compliance-enforce Client SDKs

Thin client SDKs for the [compliance-enforce](https://github.com/arkoinc-ca/compliance-enforce) sidecar service.

## Layout

```
sdks/
├── python/       # compliance-enforce-sdk on PyPI (AGPL-3.0)
├── dotnet/       # Arkoinc.ComplianceEnforce on NuGet (Apache-2.0)
├── go/           # github.com/arkoinc-ca/compliance-enforce/sdks/go (Apache-2.0)
├── java/         # ca.arkoinc:compliance-enforce-sdk on Maven Central (Apache-2.0)
└── typescript/   # @arkoinc/compliance-enforce on npm (Apache-2.0)
```

> **License note:** The server itself is AGPL-3.0. The client SDKs are Apache-2.0
> so that application code using them does not inherit the AGPL copyleft obligation.
> Running the server in a network context requires you to publish your server-side
> modifications under AGPL — the `Source:` header satisfies §13.

## Version-sync policy

All SDKs track the server's `MAJOR.MINOR` version. `PATCH` may diverge
independently per language to fix SDK-specific bugs without requiring a
server release.

| Server version | SDK target |
|---|---|
| 0.0.x | SDKs 0.0.x |
| 0.1.x | SDKs 0.1.x |
| 1.0.x | SDKs 1.0.x |

When the server cuts a new MINOR release, all SDK `MINOR` versions are bumped
in the same PR so consumers can pin `~0.1` and get compatible updates.

## v0 scaffold status

v0 SDKs implement two endpoints — `GET /healthz` and `POST /v1/audit/event` — as
working examples of the client pattern. All remaining endpoints are declared with
`TODO(phase-5.5)` stubs and a curl-equivalent comment showing the expected call.

## Phase 5.5 roadmap — completing the endpoints

Phase 5.5 will complete all 9 endpoints in all SDKs, add per-language test suites,
and publish packages to their respective registries. The per-language breakdown:

| Language | Registry | Outstanding endpoints |
|---|---|---|
| Python | PyPI | scrub-pii, dsr/*, consent/*, retention/check, bias/four-fifths, policy/evaluate |
| .NET | NuGet | same |
| Go | pkg.go.dev | same |
| Java | Maven Central | same |
| TypeScript | npm | same |

## AGPL §13 Source header

The server attaches `Source: https://github.com/arkoinc-ca/compliance-enforce`
to every HTTP response. Client SDKs include a comment in their `handleResponse` /
equivalent helper noting that callers SHOULD log or preserve this header to honour
the AGPL §13 network-use source-disclosure obligation. Operators who fork and
modify the server must update the `Source:` URL to point at their own repository.
