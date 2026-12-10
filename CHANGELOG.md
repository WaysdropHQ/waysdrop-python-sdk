# Changelog

## 2.0.0 (API 3.0.0)

- **Breaking:** package `size` is removed (`PackageSize` and `DeliveryPackage.size` are gone; the API answers a body carrying it with `400 PACKAGE_SIZE_REMOVED`).
- `create_or_update_package` takes a typed `CreatePackageBody | EditPackageBody`; create requires `weight: {"value", "unit"}` (`kg`, `g`, `lb`, `t` or `l`; 1 l counts as 0.98 kg).
- `DeliveryPackage.weightDetail`: the weight as entered.
- `WaysdropError.code`: the API's machine-readable code from `details.code`.

## 1.1.0

- OAuth submodule (`waysdrop.oauth`) — `OAuthClient`, PKCE, discovery, token, userinfo, revoke

## 1.0.1

- Comprehensive README with full API reference and examples
- Fix corrupted sync client method definitions

## 1.0.0

- Initial release: Partner API client (18 endpoints) + webhook verify/parse
- Typed response models and webhook event discriminated unions
