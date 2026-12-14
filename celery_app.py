import os
from dotenv import load_dotenv
from celery import Celery

load_dotenv()

celery = Celery(
    'rrinfo',

    broker=os.getenv(
        'CELERY_BROKER_URL',
        'redis://127.0.0.1:6379/1'
    ),

    backend=os.getenv(
        'CELERY_RESULT_BACKEND',
        'redis://127.0.0.1:6379/2'
    ),

    include=[
        'tasks.brokenlink_task',
        'tasks.sitemap_task'
    ]
)

celery.conf.update(
    task_ignore_result=True,
    worker_prefetch_multiplier=1,
    task_serializer='json',
    accept_content=['json'],
    broker_connection_retry_on_startup=True
)