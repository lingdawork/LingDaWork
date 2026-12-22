# Editions / 版本分层

LingDaWork ships two editions from one core codebase.

| | Community | Enterprise |
|---|---|---|
| License | MIT | Commercial |
| Repository | `LingDaWork-Community` (public) | `LingDaWork-Enterprise` (private) |
| Tenancy | Single tenant (`default`) | Multi-tenant, departments, tenant admins |
| Identity | OIDC, LDAP, TOTP, Passkey | + tenant-bound SAML/OIDC, SCIM, group mapping |
| Permissions | Role + ownership checks | + resource ACL, department scope |
| Audit | Basic `audit_log` | + hash chain, export, SIEM |
| Data protection | — | DLP/classification, KMS/BYOK, 国密（路线图） |
| Scale | Single process | 双副本/共享工作区/离线包；queue + worker pool（路线图） |
| Commercial | — | License 租户/席位、私有 wheel；配额/成本报表/白标/SLA（路线图） |

## One core, two builds

The enterprise edition is a separate wheel, `lingdawork-enterprise`, that
depends on `lingdawork` and registers a `lingdawork.extensions` entry point. The
community image does not contain the enterprise package.

```bash
# Community — install the wheel from the GitHub Release
pip install lingdawork-0.1.0-py3-none-any.whl

# Enterprise (private wheel delivered with the contract; not on PyPI)
pip install lingdawork-enterprise-0.1.1.dev0-py3-none-any.whl
```

The core exposes generic hooks: `tenant_resolver`, `authorizer`, `audit_sink`,
`secret_provider`, `license_provider`, `quota_provider`. Every hook has a
community-safe default. Core code never branches on edition.

## Data model

Migration 029 adds `tenant_id TEXT NOT NULL DEFAULT 'default'` to tenant-owned
tables. The community edition always runs as `default`; the enterprise edition
resolves a real tenant and adds management tables (`tenant`, `department`,
`tenant_member`, `role`, `resource_acl`, `ee_*`). Enterprise migrations never
alter core tables; a needed core column lands in core as a generic capability.

See [ADR 004](adr/004-tenant-ready-core.md) and [CONTRIBUTING](../CONTRIBUTING.md).
