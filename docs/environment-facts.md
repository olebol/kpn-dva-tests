# DVA test environment facts

Observations that are not configuration. Origins, client IDs and redirect URIs
are in [`config/environments.toml`](../config/environments.toml). Credentials
and certificates belong in local or CI secret storage.

## Authorization on `o`

**Repository-verified**

- Browser: login host `/api/authorize` without mTLS.
- Backchannel: API host `/api/token` with mTLS.
- TVS accepts the public DigiD test identities.

**Live-verified, 2026-12-02**

- Cancellation works without TVS.
- API hosts on `o`, `t`, `a` and `p` serve the leaf and 2 intermediates, which
  verify with the approved root bundle.
- Login hosts on `o`, `t`, `a` and `p` serve valid public Sectigo chains that
  verify with the system trust store.

**Test-verified, 2026-12-07**

- After the live TVS credentials and SSL settings changed, the browser flow
  reached consent and exchanged a real code. The earlier ArtifactResolve 401
  did not recur. See [run results](results/2026-12-07-auth-o.md).
- Login-host token paths answer HTTP 400 to invalid codes. LOC-AUTH-002
  expects 404.
- The live TVS settings differ from the checked-in ConfigMap, which still has
  `dva-preprod` values. No manifest change was made.

**Test-verified, 2026-12-08**

- `/fhir/stu3/metadata` on the `o` API host returns HTTP 404 with a valid
  client certificate, with both the PFX and the PEM pair. The smoke test
  expects 200, 401 or 403.

**Unknown**

- Which live setting resolved the ArtifactResolve 401.
- TVS registration for the active certificate.
- The approved PKIoverheid trust bundle for test clients.
- Whether a valid code can be redeemed on the login host.
- Whether the FHIR 404 is a routing change or an unconfigured resource server.
