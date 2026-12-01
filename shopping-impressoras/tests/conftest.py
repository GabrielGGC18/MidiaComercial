import pytest
from django.contrib.auth.models import User

from apps.catalog.models import Category
from apps.integrations.sisprinter.adapters.mock import MockAdapter
from apps.integrations.sisprinter.services import run_full_sync


@pytest.fixture
def synced(db):
    Category.objects.create(name="Impressoras", slug="impressoras")
    run_full_sync(MockAdapter())


@pytest.fixture
def admin_client(client, db):
    client.force_login(User.objects.create_superuser("adm", "", "x"))
    return client
