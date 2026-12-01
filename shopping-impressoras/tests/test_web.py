import pytest
from django.contrib.auth.models import User

from apps.agents.providers import offline_answer
from apps.catalog.models import Product

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("url", ["/", "/produtos/", "/produtos/?q=toner", "/aluguel/", "/carrinho/", "/categoria/impressoras/"])
def test_store_pages(client, synced, url):
    assert client.get(url).status_code == 200


def test_product_page_and_cart_flow(client, synced):
    p = Product.objects.get(sku="TON-CF258A")
    assert client.get(p.get_absolute_url()).status_code == 200
    client.post(f"/carrinho/adicionar/{p.id}/", {"quantity": 2})
    r = client.post("/finalizar/", {"customer_name": "Ana", "customer_email": "a@x.test", "customer_phone": "1",
                                    "fulfillment": "pickup", "accept": "on"})
    assert r.status_code == 302 and "/pedido/" in r.url
    assert client.get(r.url).status_code == 200


@pytest.mark.parametrize("url", ["/painel/", "/painel/pedidos/", "/painel/estoque/", "/painel/vendas/", "/painel/produtos/",
                                 "/painel/integracao/", "/painel/assistente/", "/painel/aluguel/",
                                 "/painel/relatorios/vendas.csv", "/api/v1/admin/dashboard/", "/api/v1/integrations/sisprinter/status/"])
def test_panel_pages(admin_client, synced, url):
    assert admin_client.get(url).status_code == 200


def test_panel_requires_login(client):
    assert client.get("/painel/").status_code == 302


def test_public_api_hides_cost(client, synced):
    data = client.get("/api/v1/catalog/products/").json()
    assert data["count"] == 22 and "cost" not in data["results"][0]


def test_agent_offline_and_permissions(synced):
    adm = User.objects.create_superuser("a", "", "x")
    text, calls = offline_answer("Como foram as vendas nos últimos 7 dias?", adm)
    assert "faturamento" in text and calls[0]["tool"] == "get_sales_report"
    nobody = User.objects.create_user("b", password="x", is_staff=True)
    text, _ = offline_answer("faturamento do mês", nobody)
    assert "permissão" in text
