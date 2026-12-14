import secrets
import string
import re


SYMBOLS = '!@#$%^&*()-_=+[]{}:;,.?'

SIMILAR_CHARACTERS = 'Il1O0o'

COMMON_PASSWORDS = {
    'password',
    'password123',
    '123456',
    '123456789',
    '12345678',
    'qwerty',
    'admin',
    'admin123',
    'welcome',
    'letmein',
    'iloveyou',
    'abc123',
    'qwerty123'
}


def generate_password(
    length=20,
    uppercase=True,
    lowercase=True,
    numbers=True,
    symbols=True,
    exclude_similar=True,
    quantity=1
):

    if type(length) is not int or not 8 <= length <= 128:

        raise ValueError(
            'Password length must be between 8 and 128'
        )

    if type(quantity) is not int or not 1 <= quantity <= 50:

        raise ValueError(
            'Quantity must be between 1 and 50'
        )

    groups = []

    if uppercase:
        groups.append(string.ascii_uppercase)

    if lowercase:
        groups.append(string.ascii_lowercase)

    if numbers:
        groups.append(string.digits)

    if symbols:
        groups.append(SYMBOLS)

    if not groups:

        raise ValueError(
            'Select at least one character type'
        )

    if exclude_similar:

        groups = [

            ''.join(
                char for char in group
                if char not in SIMILAR_CHARACTERS
            )

            for group in groups

        ]

    characters = ''.join(groups)

    passwords = []

    for _ in range(quantity):

        while True:

            password = ''.join(

                secrets.choice(characters)

                for _ in range(length)

            )

            # Ensure every selected character type exists

            if all(

                any(char in group for char in password)

                for group in groups

            ):

                passwords.append(password)

                break

    return {
        'passwords': passwords,
        'length': length,
        'quantity': quantity,
        'character_pool_size': len(characters)
    }


def check_password_strength(password):

    if not isinstance(password, str):

        raise ValueError(
            'Password must be a string'
        )

    if len(password) > 256:

        raise ValueError(
            'Maximum password length is 256'
        )

    length = len(password)

    uppercase = bool(
        re.search(r'[A-Z]', password)
    )

    lowercase = bool(
        re.search(r'[a-z]', password)
    )

    numbers = bool(
        re.search(r'[0-9]', password)
    )

    symbols = bool(
        re.search(r'[^a-zA-Z0-9\s]', password)
    )

    repeated = bool(
        re.search(r'(.)\1{2,}', password)
    )

    sequence = bool(
        re.search(
            r'1234|2345|3456|abcd|qwerty|asdf',
            password,
            re.IGNORECASE
        )
    )

    common_password = (
        password.lower() in COMMON_PASSWORDS
        or bool(
            re.fullmatch(
                r'(password|admin|qwerty|welcome|letmein|iloveyou)[0-9!@#$]*',
                password,
                re.IGNORECASE
            )
        )
    )

    score = min(length * 4, 72)

    score += sum([
        uppercase,
        lowercase,
        numbers,
        symbols
    ]) * 7

    suggestions = []

    if length < 15:

        suggestions.append(
            'Use at least 15 characters'
        )

    if repeated:

        score -= 15

        suggestions.append(
            'Avoid repeated characters'
        )

    if sequence:

        score -= 15

        suggestions.append(
            'Avoid predictable sequences'
        )

    if common_password:

        score = min(score, 10)

        suggestions.append(
            'Avoid commonly used passwords'
        )

    if length < 8:

        score = min(score, 25)

    elif length < 15:

        score = min(score, 59)

    score = max(0, min(score, 100))

    if not password:

        score = 0

        strength = 'Enter Password'

    elif score < 30:

        strength = 'Very Weak'

    elif score < 50:

        strength = 'Weak'

    elif score < 70:

        strength = 'Fair'

    elif score < 85:

        strength = 'Strong'

    else:

        strength = 'Very Strong'

    suggestions.append(
        'Use a unique password for every account'
    )

    return {

        'score': score,

        'strength': strength,

        'length': length,

        'checks': {

            'minimum_length': length >= 15,

            'uppercase': uppercase,

            'lowercase': lowercase,

            'numbers': numbers,

            'symbols': symbols,

            'repeated_characters': repeated,

            'predictable_sequence': sequence,

            'common_password': common_password

        },

        'suggestions': suggestions

    }