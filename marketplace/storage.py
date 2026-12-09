from django.conf import settings
from django.core.files.storage import FileSystemStorage


def private_storage():
    """Storage for sensitive uploads (DBS certificates): lives outside
    MEDIA_ROOT and has no public URL."""
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT)