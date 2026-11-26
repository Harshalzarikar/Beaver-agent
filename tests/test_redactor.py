from src.utils.redactor import redactor


def test_redacts_email_phone_and_card():
    text = "Email ada@example.com, call 415-555-1212, card 4111 1111 1111 1111."
    safe = redactor.redact(text)
    assert "ada@example.com" not in safe
    assert "415-555-1212" not in safe
    assert "4111" not in safe
    assert "[EMAIL_REDACTED]" in safe
    assert "[PHONE_REDACTED]" in safe
    assert "[CREDIT_CARD_REDACTED]" in safe


def test_leaves_plain_prose_alone():
    text = "Hello from Acme Corp."
    assert redactor.redact(text) == text
