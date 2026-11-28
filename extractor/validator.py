import requests

BASE_URL = 'https://api.easi.utoronto.ca/ttb'


def verify(course_codes: list[str]) -> dict[str, str]:
    results = {}

    for code in course_codes:
        response = requests.get(
            f'{BASE_URL}/getCoursesByCodeAndSectionCode/{code}',
            headers={'Accept': 'application/json'},
            timeout=15
        )

        if response.status_code == 404:
            results[code] = 'not_found_in_ttb'
            print(f'{code}: Not found')
            continue

        response.raise_for_status()

        courses = response.json()['payload']['pageableCourse']['courses']

        if any(course['code'] == code for course in courses):
            results[code] = 'found_in_ttb'
            print(f'{code}: Found')
        else:
            results[code] = 'not_found_in_ttb'
            print(f'{code}: Not found')

    return results