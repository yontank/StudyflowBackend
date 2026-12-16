from tests.utils.utils import random_digit_numbers, random_lower_string


def create_random_course_stub():
    name = random_lower_string()
    prof_name = random_lower_string()
    code = random_digit_numbers(5)

    return (name, prof_name, code)
