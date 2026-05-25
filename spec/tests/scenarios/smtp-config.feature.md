# Scenarios: SMTP config CRUD + test send

```gherkin
Feature: SMTP config management

  Scenario: create SMTP config encrypts the password
    Given admin "alice" is authenticated
    When admin POSTs /api/settings/smtp with {name: "DH", host: "smtp.dreamhost.com", port: 587, username: "noreply@example.com", password: "s3cret!"}
    Then response is 201
    And a row exists in smtp_configs with created_by = alice
    And the row's encrypted_password column does NOT contain "s3cret!" (plaintext)
    And the row's encrypted_password can be decrypted with ENCRYPTION_KEY back to "s3cret!"

  Scenario: read SMTP config masks the password
    Given an smtp_configs row exists for admin "alice"
    When admin GETs /api/settings/smtp
    Then response is 200
    And the password field in the response body is masked (e.g. "••••••••")
    And the response does NOT contain the encrypted bytes (no leaking the ciphertext either)
    And the response does NOT contain the plaintext

  Scenario: send test email goes to authenticated user only
    Given admin "alice" with email "alice@example.com" is authenticated
    And alice has an active smtp_configs row
    When admin POSTs /api/settings/smtp/{config_id}/test with body {recipient: "victim@example.com"}
    Then a test email is sent to alice@example.com  
    And NO email is sent to victim@example.com

  Scenario: send test with no SMTP config returns helpful error
    Given admin "alice" is authenticated
    And alice has NO smtp_configs rows
    When admin POSTs /api/settings/smtp/test
    Then response is 400 or similar
    And error message references "no SMTP config configured"

  Scenario: delete SMTP config removes it from resolver
    Given admin "alice" has an active smtp_configs row C
    When admin DELETEs /api/settings/smtp/{C.id}
    Then response is 204
    And no smtp_configs row exists with id = C.id
    And next send_email for alice falls back to system-default SMTP_* env vars
```
