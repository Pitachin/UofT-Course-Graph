import json
import re
from validator import verify

PATTERN = (
    r'\b(?:'
    r'[A-Z]{3}\d{3}[HY][015]|'
    r'[A-Z]{4}\d{2}[HY]3|'
    r'[A-Z]{3}\d{4}[HY]|'
    r'KPE433H|ARC2016|ARC3300|RSM2026'
    r')\b'
)


def _load_json(file: str) -> list[dict]:
    """Load course records from a JSON file."""
    with open(file, 'r', encoding='utf-8') as f:
        return json.load(f)


def _save_json(courses: list[dict], file: str) -> None:
    """Save extracted course records to a JSON file."""
    with open(file, 'w', encoding='utf-8') as f:
        json.dump(courses, f, indent=4, ensure_ascii=False)


def _extract_references(text: str | None) -> list[str]:
    """Extract unique course codes from the given text."""
    if text is None:
        return []

    return list(dict.fromkeys(re.findall(PATTERN, text)))


def _extract_courses(courses: list[dict]) -> None:
    """Extract course references from academic requirements."""
    fields = ['prereq', 'exclusion', 'corequisite']
    for course in courses:
        for field in fields:
            course[f'{field}_codes'] = _extract_references(course[field])


def _detect_unknown_references(courses: list[dict]) -> dict[str, list[str]]:
    """Detect prerequisite references absent from the dataset."""
    codes = {course['code'] for course in courses}
    unknown = {}

    for course in courses:
        for prereq in course['prereq_codes']:
            if prereq not in codes:
                if prereq not in unknown:
                    unknown[prereq] = []

                unknown[prereq].append(course['code'])

    return unknown


def main() -> None:
    """Extract course references from the cleaned dataset."""
    courses = _load_json('data/uoft_cleaned.json')

    _extract_courses(courses)

    unknown = _detect_unknown_references(courses)

    _save_json(courses, 'data/uoft_extracted.json')

    # print(f'Total courses: {len(courses)}')
    # print(f'Unknown prerequisite references: {len(unknown)}')
    # for prereq, courses in sorted(unknown.items()):
    #     print(f'{prereq}: {courses}')

    result = verify(list(unknown.keys()))

    records = {}

    for code in unknown:
        records[code] = {
            'referenced_by': unknown[code],
            'ttb_status': result[code]
        }

    with open('data/unknown_references.json', 'w', encoding='utf-8') as f:
        json.dump(records, f, indent=4, ensure_ascii=False)


if __name__ == '__main__':
    main()