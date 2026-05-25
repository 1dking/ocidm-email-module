# Scenarios: password reset

Gherkin-style scenarios any port can implement against. Per Ambiguity F (RECOMMEND both — extracted OSM tests + spec-level scenarios), these are the spec-level half.

```gherkin
Feature: password reset

  Scenario: happy path
    Given user "alice@example.com" exists and is active
    When user POSTs /api/auth/password-reset/request with email "alice@example.com"
    Then response is 200
    And exactly one row exists in password_reset_tokens for alice
    And the row's token_hash is NOT the plaintext token
    And an email is sent to alice@example.com
    And the email contains the reset link with the plaintext token

  Scenario: no-enumeration on unknown email
    Given no user exists with email "nobody@nope.example"
    When user POSTs /api/auth/password-reset/request with email "nobody@nope.example"
    Then response is 200
    And no row is added to password_reset_tokens
    And no email is sent

  Scenario: no-enumeration on inactive user
    Given user "carol@example.com" exists with is_active=false
    When user POSTs /api/auth/password-reset/request with email "carol@example.com"
    Then response is 200
    And no row is added to password_reset_tokens
    And no email is sent

  Scenario: rate limit hides 4th request as no-op
    Given user "alice@example.com" exists and is active
    And 3 password_reset_tokens exist for alice within the last hour
    When user POSTs /api/auth/password-reset/request with email "alice@example.com"
    Then response is 200
    And no NEW row is added to password_reset_tokens
    And no email is sent

  Scenario: sibling-token invalidation on issue
    Given user "alice@example.com" exists and is active
    And 1 unused password_reset_token T1 exists for alice
    When user POSTs /api/auth/password-reset/request with email "alice@example.com"
    Then response is 200
    And T1.used_at is now NOT NULL
    And a new row T2 is created with used_at = NULL
    And T1 cannot be confirmed (returns 400 "Invalid or expired reset link")

  Scenario: confirm with valid token
    Given password_reset_token T exists for user "alice@example.com" with used_at = NULL and not expired
    When user POSTs /api/auth/password-reset/confirm with token T's plaintext and new_password "NewPass123"
    Then response is 200
    And response body contains access_token and refresh_token
    And alice's hashed_password matches "NewPass123"
    And T.used_at is now NOT NULL

  Scenario: confirm with already-used token
    Given password_reset_token T exists for user "alice@example.com" with used_at = NOT NULL
    When user POSTs /api/auth/password-reset/confirm with token T's plaintext and any password
    Then response is 400
    And response body has generic "Invalid or expired reset link" message

  Scenario: confirm with expired token
    Given password_reset_token T exists for user "alice@example.com" with expires_at = 2 hours ago
    When user POSTs /api/auth/password-reset/confirm with token T's plaintext and any password
    Then response is 400
    And response body has generic "Invalid or expired reset link" message

  Scenario: confirm invalidates sibling tokens
    Given password_reset_tokens T1, T2 exist for user "alice@example.com" with used_at = NULL and not expired
    When user POSTs /api/auth/password-reset/confirm with T1's plaintext and a new password
    Then response is 200
    And T1.used_at is now NOT NULL
    And T2.used_at is now NOT NULL

  Scenario: confirm invalidates refresh tokens
    Given user "alice@example.com" has 2 active refresh_tokens (revoked = FALSE)
    And password_reset_token T exists for alice with used_at = NULL and not expired
    When user POSTs /api/auth/password-reset/confirm with T's plaintext and a new password
    Then response is 200
    And both refresh_tokens are now revoked = TRUE

  Scenario: confirm fires password_changed email
    Given password_reset_token T exists for user "alice@example.com" with used_at = NULL and not expired
    When user POSTs /api/auth/password-reset/confirm with T's plaintext and a new password
    Then response is 200
    And a password_changed email is sent to alice@example.com
    And the email content references the change timestamp
```
