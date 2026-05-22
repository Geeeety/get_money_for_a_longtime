import json
import re


def _empty_result() -> dict:
    return {
        "analysis": "",
        "advice": "",
        "risks": "",
        "inaction_reason": "",
        "data_completeness_note": "",
        "suggested_action": "观察",
        "risk_level": "中",
    }


def parse_asset_analysis_response(text: str) -> dict:
    result = _empty_result()
    parsed = _parse_json_response(text)
    if parsed:
        result.update({k: str(v).strip() for k, v in parsed.items() if k in result and v is not None})
        return result

    result.update(_parse_section_response(text))
    return result


def _parse_json_response(text: str) -> dict | None:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None


def _parse_section_response(text: str) -> dict:
    section_map = {
        "分析": "analysis",
        "建议": "advice",
        "风险": "risks",
        "不行动理由": "inaction_reason",
    }
    result = {}
    current_key = None
    buffer = []

    def flush():
        if current_key:
            result[current_key] = "\n".join(buffer).strip()

    for line in text.splitlines():
        marker = _section_marker(line)
        if marker:
            flush()
            current_key = section_map.get(marker)
            buffer = []
            continue
        if current_key:
            buffer.append(line)
    flush()
    return result


def _section_marker(line: str) -> str | None:
    original = line.strip()
    stripped = original.strip("=：: ")
    for marker in ("不行动理由", "分析", "建议", "风险"):
        if stripped == marker:
            return marker
    return None
