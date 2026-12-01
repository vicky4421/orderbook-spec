import re
from typing import Annotated, Any

from pydantic import BeforeValidator, EmailStr


def reject_control_characters(value: Any) -> Any:
    if not isinstance(value, str):
        raise ValueError("string fields must contain text")
    if "\x00" in value or any(ord(char) < 32 and char != " " or ord(char) == 127 for char in value):
        raise ValueError("control characters and null bytes are not allowed")
    return value


def strip_whitespace(value: Any) -> Any:
    value = reject_control_characters(value)
    return value.strip()


def normalize_human_text(value: Any) -> Any:
    value = strip_whitespace(value)
    return re.sub(r"\s+", " ", value)


def normalize_username(value: Any) -> Any:
    value = strip_whitespace(value).lower()
    if not re.fullmatch(r"[a-z0-9_-]{3,30}", value):
        raise ValueError("username must be 3-30 characters containing lowercase letters, digits, underscores, or hyphens")
    return value


def normalize_email(value: Any) -> Any:
    return strip_whitespace(value).lower()


def normalize_contact_number(value: Any) -> Any:
    value = strip_whitespace(value)
    if not re.fullmatch(r"\+?[0-9]{10,15}", value):
        raise ValueError("contact_number must contain 10 to 15 digits and may start with +")
    return value


def validate_password(value: Any) -> Any:
    if not isinstance(value, str):
        raise ValueError("password must be text")
    if "\x00" in value:
        raise ValueError("control characters and null bytes are not allowed")
    if len(value) < 8 or len(value) > 128:
        raise ValueError("password must be 8 to 128 characters")
    return value


StrictString = Annotated[str, BeforeValidator(strip_whitespace)]
HumanText = Annotated[str, BeforeValidator(normalize_human_text)]
Username = Annotated[str, BeforeValidator(normalize_username)]
EmailText = Annotated[EmailStr, BeforeValidator(normalize_email)]
ContactNumber = Annotated[str, BeforeValidator(normalize_contact_number)]
Password = Annotated[str, BeforeValidator(validate_password)]
