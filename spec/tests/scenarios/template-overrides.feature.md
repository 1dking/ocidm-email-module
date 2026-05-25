# Scenarios: template overrides

```gherkin
Feature: email template overrides

  Scenario: admin saves a subject override
    Given admin "alice" is authenticated
    When admin PUTs /api/admin/email-templates/welcome with {subject_override: "Welcome aboard, {user_name}!"}
    Then response is 200
    And email_template_overrides has a row for (alice, "welcome") with the subject

  Scenario: rendered email uses the override subject
    Given an email_template_overrides row exists for alice with template_key="welcome", subject_override="Welcome aboard, {user_name}!"
    When the system sends a welcome email for alice with user_name="Alice Smith"
    Then the email subject is "Welcome aboard, Alice Smith!"
    And the email body is the system default body

  Scenario: rejects unknown placeholder
    Given admin "alice" is authenticated
    When admin PUTs /api/admin/email-templates/welcome with {body_override: "Hi {nonexistent_var}, welcome!"}
    Then response is 400
    And error message references "unknown placeholder"
    And no row is added to email_template_overrides

  Scenario: HTML-escape on placeholder injection
    Given an email_template_overrides row exists for alice with template_key="welcome", body_override="Hi {user_name}"
    When the system sends a welcome email for alice with user_name="<script>alert(1)</script>"
    Then the rendered email body contains the literal text "&lt;script&gt;alert(1)&lt;/script&gt;"
    And the rendered email body does NOT contain a parseable <script> tag

  Scenario: Jinja2 syntax in override is treated as literal text
    Given an email_template_overrides row exists for alice with template_key="welcome", body_override="{{ user.password }}"
    When the system sends a welcome email for alice
    Then the rendered email body contains the literal text "{{ user.password }}"
    And no attribute lookup is performed
    And no field from the user object leaks into the rendered output

  Scenario: reset to default removes the override
    Given an email_template_overrides row exists for alice with template_key="welcome"
    When admin DELETEs /api/admin/email-templates/welcome
    Then response is 204
    And no row exists in email_template_overrides for (alice, "welcome")
    And the next welcome email for alice uses the system default subject and body
```
