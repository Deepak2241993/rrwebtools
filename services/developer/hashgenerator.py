import hashlib
import hmac
import re


MAX_TEXT_SIZE = 2 * 1024 * 1024

MAX_FILE_SIZE = 20 * 1024 * 1024


ALGORITHMS = {

    'md5': 'MD5',

    'sha1': 'SHA-1',

    'sha224': 'SHA-224',

    'sha256': 'SHA-256',

    'sha384': 'SHA-384',

    'sha512': 'SHA-512',

    'sha3_256': 'SHA3-256',

    'sha3_512': 'SHA3-512',

    'blake2b': 'BLAKE2b',

    'blake2s': 'BLAKE2s'

}


def create_hash(algorithm):

    if algorithm not in ALGORITHMS:

        raise ValueError('Invalid hash algorithm')

    return hashlib.new(algorithm)


def generate_hashes(data, algorithm='all'):

    if algorithm == 'all':

        selected = list(ALGORITHMS.keys())

    else:

        if algorithm not in ALGORITHMS:

            raise ValueError('Invalid hash algorithm')

        selected = [algorithm]

    results = []

    for name in selected:

        hash_object = create_hash(name)

        hash_object.update(data)

        digest = hash_object.hexdigest()

        results.append({

            'algorithm': name,

            'name': ALGORITHMS[name],

            'hash': digest,

            'length': len(digest),

            'bits': hash_object.digest_size * 8

        })

    return results


# Text Hash Generator

def generate_text_hash(text, algorithm='all'):

    if not isinstance(text, str):

        raise ValueError('Input must be a string')

    data = text.encode('utf-8')

    if len(data) > MAX_TEXT_SIZE:

        raise ValueError('Maximum text size is 2 MB')

    return {

        'type': 'text',

        'input_size': len(data),

        'character_count': len(text),

        'hashes': generate_hashes(data, algorithm)

    }


# File Hash Generator

def generate_file_hash(file, algorithm='all'):

    if algorithm == 'all':

        selected = list(ALGORITHMS.keys())

    else:

        if algorithm not in ALGORITHMS:

            raise ValueError('Invalid hash algorithm')

        selected = [algorithm]

    hash_objects = {

        name: create_hash(name)

        for name in selected

    }

    file_size = 0

    while True:

        chunk = file.stream.read(65536)

        if not chunk:

            break

        file_size += len(chunk)

        if file_size > MAX_FILE_SIZE:

            raise ValueError(
                'Maximum file size is 20 MB'
            )

        for hash_object in hash_objects.values():

            hash_object.update(chunk)

    results = []

    for name, hash_object in hash_objects.items():

        digest = hash_object.hexdigest()

        results.append({

            'algorithm': name,

            'name': ALGORITHMS[name],

            'hash': digest,

            'length': len(digest),

            'bits': hash_object.digest_size * 8

        })

    return {

        'type': 'file',

        'filename': file.filename,

        'input_size': file_size,

        'hashes': results

    }


# Hash Verification

def verify_hash(text, expected_hash, algorithm):

    if not isinstance(expected_hash, str):

        raise ValueError('Invalid expected hash')

    expected_hash = expected_hash.strip().lower()

    hash_object = create_hash(algorithm)

    expected_length = hash_object.digest_size * 2

    if len(expected_hash) != expected_length:

        raise ValueError(
            f'Hash must contain {expected_length} characters'
        )

    if not re.fullmatch(r'[a-f0-9]+', expected_hash):

        raise ValueError(
            'Hash must contain hexadecimal characters'
        )

    result = generate_text_hash(text, algorithm)

    generated_hash = result['hashes'][0]['hash']

    matched = hmac.compare_digest(

        generated_hash,

        expected_hash

    )

    return {

        'algorithm': algorithm,

        'generated_hash': generated_hash,

        'expected_hash': expected_hash,

        'matched': matched,

        'input_size': result['input_size']

    }