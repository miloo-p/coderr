from django.contrib.auth.hashers import PBKDF2PasswordHasher


class FastPBKDF2PasswordHasher(PBKDF2PasswordHasher):
    """
    PBKDF2 with fewer iterations for the small, throttled demo server.
    """

    iterations = 100_000
