# Step 16 Gemini Integration — Research Note

Research checked on 2026-12-06 against Google documentation.

## Current interface findings

- Official Python package: `google-genai`; import `from google import genai` and typed options via `from google.genai import types`. The SDK accepts explicit API keys with `genai.Client(api_key=...)` and documents automatic `GEMINI_API_KEY` discovery. CompanyIQ should pass its backend-configured key explicitly rather than depending on global environment precedence.
- Official SDK docs still document `client.models.generate_content(model=..., contents=..., config=types.GenerateContentConfig(...))`. The SDK's current JSON-schema example accepts a Pydantic model via `response_mime_type='application/json'` and `response_schema=...`; responses expose `.text` and `.parsed`.
- Google's current Structured Outputs guide foregrounds the Interactions API (`client.interactions.create(..., response_format={"type":"text","mime_type":"application/json","schema":...})`). The SDK also continues to document `models.generate_content` Pydantic structured output. For this API, use the simplest supported `models.generate_content` interface if its supported model/reference checks pass; validate the returned value again with our own Pydantic schema. Do not copy generated numeric facts as calculations.
- Keep prompt/payload bounded and structured. Send existing service results, not raw uploaded rows. The official SDK structured-output guide recommends not duplicating the expected schema in the prompt.
- Google API error reference lists 429 rate-limit/quota errors and recommends wait/exponential backoff; 503 recommends exponential backoff; 504 is a deadline/timeout; invalid requests are 400. Backend should map these to controlled API errors and avoid leaking provider details/secrets. No automatic retry is required for this synchronous request path.

## Sources

- Gemini quickstart: https://ai.google.dev/gemini-api/docs/quickstart
- Gemini model reference: https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash
- Structured output guide: https://ai.google.dev/gemini-api/docs/structured-output
- Python SDK documentation: https://googleapis.github.io/python-genai/
- Python SDK submodules/API reference: https://googleapis.github.io/python-genai/genai.html
- API errors: https://ai.google.dev/gemini-api/docs/api-errors

## Implementation checks remaining

- Check the current installed/reproducible `google-genai` package version and its timeout option and exception classes before pinning requirements or writing exception handling.
- No `GEMINI_API_KEY` is available in this sandbox, so production calls must be mocked in tests and live API verification reported as unavailable unless the environment changes.


## Installed SDK verification

The project virtual environment was used to inspect the then-current PyPI release, `google-genai==3.7.0`. `types.HttpOptions.timeout` is an integer measured in milliseconds. The documented sync `client.models.generate_content` signature has no per-call timeout parameter, so configure `HttpOptions(timeout=timeout_seconds * 1000)` on client construction. The installed `google.genai.errors` module exposes `APIError`, `ClientError`, and `ServerError`; provider HTTP status is available as `APIError.code`, and the parsed message as `.message`. The package is available and installed for local mocked tests; no API key is configured.
