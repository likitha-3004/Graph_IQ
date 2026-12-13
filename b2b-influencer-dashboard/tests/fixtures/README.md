# API fixtures

Every file in `api/` is a real response from the GraphIQ FastAPI app (API 6.2.0, dataset
2.0.0+8695079e134d), captured in-process with FastAPI's TestClient against the committed
dataset. The only edit is `login.json`, whose `access_token` is replaced by `test-token`.

The tests feed these bodies to the frontend through a mocked `fetch`, so every value a
test asserts on is traceable to an actual backend response. `tests/lib.test.ts` also checks
that each file still matches the JSON Schemas in `app/lib/api-schemas.json`; if the backend
contract changes, regenerate both (`npm run sync:api`, then recapture these files).
