# DVA test environment facts

Environment-specific observations. Public origins, client IDs, redirect URIs
and scopes are in [`config/environments.toml`](../config/environments.toml).
Credentials and certificates belong in local or CI secret storage.

## Authorization

- Tests use the login host for `/2.0.0/oauth2/authorize` and the API host for
  `/2.0.0/oauth2/token`: [test paths](../tests/helpers/config.py).
- Public `/2.0.0/oauth2/*` paths are mapped to `/api/*`; the responsible
  routing layer is unknown, presumably F5.

**Unknown**

- Whether TVS is registered for the active certificate.
- Which approved PKIoverheid root bundle test clients must use.
- Whether a real code can be redeemed on the login host.
- Whether FHIR 404 is routing or resource-server configuration.
