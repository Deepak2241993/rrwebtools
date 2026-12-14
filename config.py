import os
from dotenv import load_dotenv

load_dotenv()


class Config:

    SECRET_KEY = os.environ['SECRET_KEY']

    DEBUG = os.getenv('APP_DEBUG', 'False').lower() == 'true'

    MYSQL_HOST = os.getenv('MYSQL_HOST')
    MYSQL_USER = os.getenv('MYSQL_USER')
    MYSQL_PASSWORD = os.getenv('MYSQL_PASSWORD')
    MYSQL_DB = os.getenv('MYSQL_DB')

    GUEST_DAILY_LIMIT = int(
        os.getenv('GUEST_DAILY_LIMIT', '30')
    )

    GUEST_MINUTE_LIMIT = int(
        os.getenv('GUEST_MINUTE_LIMIT', '5')
    )

    USER_DAILY_LIMIT = int(
        os.getenv('USER_DAILY_LIMIT', '100')
    )

    USER_MINUTE_LIMIT = int(
        os.getenv('USER_MINUTE_LIMIT', '10')
    )

    RATELIMIT_STORAGE_URI = os.getenv(
        'RATELIMIT_STORAGE_URI', 'memory://'
    )