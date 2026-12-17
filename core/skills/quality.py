"""Small, dependency-free JSON Schema subset for declarative skill contracts."""
from __future__ import annotations

import json
from typing import Any


def validate_schema(schema: dict[str, Any], value: Any, *, max_errors: int = 20) -> list[str]:
    """Validate bounded object/string/number/boolean/array contracts without executing schemas."""
    if not isinstance(schema, dict) or max_errors < 1 or max_errors > 50:
        raise ValueError("A valid schema and bounded error limit are required.")
    errors: list[str] = []

    def add(path: str, message: str) -> None:
        if len(errors) < max_errors:
            errors.append(f"{path}: {message}")

    def visit(spec: dict[str, Any], item: Any, path: str, depth: int) -> None:
        if len(errors) >= max_errors:
            return
        if depth > 8:
            add(path, "schema nesting exceeds the supported depth")
            return
        expected = spec.get("type")
        valid = {
            "object": lambda x: isinstance(x, dict),
            "array": lambda x: isinstance(x, list),
            "string": lambda x: isinstance(x, str),
            "integer": lambda x: isinstance(x, int) and not isinstance(x, bool),
            "number": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
            "boolean": lambda x: isinstance(x, bool),
        }
        if expected not in valid:
            add(path, "unsupported or missing schema type")
            return
        if not valid[expected](item):
            add(path, f"expected {expected}")
            return
        if "enum" in spec and item not in spec["enum"]:
            add(path, "value is not in the allowed enum")
        if expected == "string":
            if len(item) < int(spec.get("minLength", 0)):
                add(path, "string is shorter than minLength")
            if len(item) > int(spec.get("maxLength", 100000)):
                add(path, "string exceeds maxLength")
        elif expected in {"integer", "number"}:
            if "minimum" in spec and item < spec["minimum"]:
                add(path, "number is below minimum")
            if "maximum" in spec and item > spec["maximum"]:
                add(path, "number exceeds maximum")
        elif expected == "array":
            if len(item) < int(spec.get("minItems", 0)):
                add(path, "array has fewer than minItems")
            if len(item) > int(spec.get("maxItems", 1000)):
                add(path, "array exceeds maxItems")
            item_schema = spec.get("items")
            if item_schema is not None:
                if not isinstance(item_schema, dict):
                    add(path, "items schema is malformed")
                else:
                    for index, child in enumerate(item[:100]):
                        visit(item_schema, child, f"{path}[{index}]", depth + 1)
        elif expected == "object":
            required = spec.get("required", [])
            properties = spec.get("properties", {})
            if not isinstance(required, list) or not isinstance(properties, dict):
                add(path, "required/properties schema is malformed")
                return
            for key in required:
                if not isinstance(key, str):
                    add(path, "required field names must be strings")
                elif key not in item:
                    add(path, f"missing required field '{key}'")
            for key, child in item.items():
                if not isinstance(key, str) or len(key) > 160:
                    add(path, "object contains an invalid field name")
                    continue
                if key in properties:
                    child_schema = properties[key]
                    if not isinstance(child_schema, dict):
                        add(f"{path}.{key}", "property schema is malformed")
                    else:
                        visit(child_schema, child, f"{path}.{key}", depth + 1)
                elif spec.get("additionalProperties") is False:
                    add(f"{path}.{key}", "additional properties are not allowed")

    if len(json.dumps(value, ensure_ascii=False, default=str)) > 100000:
        return ["$: payload exceeds 100 KB"]
    visit(schema, value, "$", 0)
    return errors
