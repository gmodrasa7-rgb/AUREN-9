# Discovery Retry and Recovery Policy v0.1

Status: IMPLEMENTED IN DRAFT PR #43 / REVIEW REQUIRED

## Policy

The metadata discovery client retries only transient failures:
- HTTP 429, 500, 502, 503, 504;
- urllib URL/network errors and timeouts.

Default retry budget: two retries after the first attempt (three total attempts).
Backoff: 1 second, then 2 seconds, capped at 8 seconds.
When a valid `Retry-After` header is present, numeric seconds or an HTTP date
are honored with a 10-second maximum wait. Invalid headers fall back to
bounded exponential backoff.

The retry configuration is constrained to 0–3 retries. The default remains 2.

Non-transient HTTP client errors (for example 400) are not retried.
Malformed JSON is not retried because it may indicate a provider response
contract problem rather than a transient transport failure.

## Preservation and isolation

- Existing SQLite schema and source records are unchanged.
- Existing ingestion-run error/status recording remains in place.
- OpenAlex and Crossref remain separately processed; a provider failure does
  not prevent the other provider from being attempted in the `all` mode.
- No candidate is automatically accepted because a retry succeeded.
- No new API, service, paid dependency, or scheduler is introduced.

## Tests

Mocked deterministic tests cover:
1. transient 5xx then success;
2. 429 with Retry-After capped at 10 seconds;
3. non-transient 400 without retry;
4. temporary network error then success;
5. bounded retry exhaustion;
6. invalid retry configuration.

The tests patch sleep and network access; they do not make real provider
requests or wait during execution.

## Limits

- Retries do not guarantee provider availability.
- A retry budget can increase worst-case request duration; current provider
  timeout remains applied per attempt.
- This does not implement a circuit breaker, global rate limiter, or
  provider-wide coordination across concurrent processes.
- Provider quotas and terms still apply.

## Decision

KEEP bounded retries if CI passes.
HOLD any increase in retry count or timeout until observed provider failure
data justifies it.
