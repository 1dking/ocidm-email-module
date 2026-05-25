# Scenarios: admin invite

```gherkin
Feature: admin invite

  Scenario: happy path — send_invite=true
    Given admin "alice" is authenticated
    And no user exists with email "bob@example.com"
    When admin POSTs /api/admin/users with {email: "bob@example.com", full_name: "Bob", role: "team_member", send_invite: true}
    Then response is 201
    And response body contains invite_link
    And response body has email_sent: true
    And response body has email_send_attempted: true
    And users table has a row for bob with is_active = FALSE
    And users.invite_token_hash is set (not the plaintext token)
    And an admin_invite email was sent to bob@example.com

  Scenario: send_invite=false still creates user and returns invite_link
    Given admin "alice" is authenticated
    When admin POSTs /api/admin/users with {email: "bob@example.com", full_name: "Bob", send_invite: false}
    Then response is 201
    And response body contains invite_link
    And response body has email_sent: false
    And response body has email_send_attempted: false
    And NO admin_invite email was sent

  Scenario: SMTP failure does NOT block user creation
    Given admin "alice" is authenticated
    And SMTP is misconfigured (will fail to send)
    When admin POSTs /api/admin/users with {email: "bob@example.com", send_invite: true}
    Then response is 201
    And users table has a row for bob
    And response body contains invite_link
    And response body has email_sent: false
    And response body has email_send_attempted: true
    And the admin can copy the invite_link as a manual fallback

  Scenario: invite acceptance fires welcome email
    Given user "bob" exists with invite_token_hash set and is_active = FALSE
    When bob POSTs /api/auth/invite/accept with {token: <plaintext>, password: "secret"}
    Then response is 200
    And users.is_active is now TRUE
    And users.invite_token_hash is now NULL
    And a welcome email is sent to bob@example.com

  Scenario: invite acceptance with expired token
    Given user "bob" exists with invite_expires_at = 1 hour ago and is_active = FALSE
    When bob POSTs /api/auth/invite/accept with {token: <plaintext>, password: "secret"}
    Then response is 400
    And error message is generic ("Invalid or expired invite link")
    And bob remains is_active = FALSE
```
