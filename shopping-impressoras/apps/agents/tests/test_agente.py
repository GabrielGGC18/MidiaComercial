import pytest
from django.contrib.auth.models import Group, User

from apps.agents.avaliacao import avaliar_offline, frases, relatorio
from apps.agents.ferramentas import ArgumentoInvalido, FerramentaNegada, obter, validar_args
from apps.agents.models import ChamadaFerramenta, PropostaAgente
from apps.agents.orquestrador import SessaoInvalida, processar
from apps.agents.privacidade import mascarar, restaurar
from apps.agents.services import PropostaErro, confirmar, rejeitar
from apps.catalog.models import Product
from apps.orders.models import Order
from apps.orders.services import CartLine, place_order

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(db):
    return User.objects.create_superuser("adm", "", "x")


@pytest.fixture
def atendente(db):
    u = User.objects.create_user("at", password="x", is_staff=True)
    u.groups.add(Group.objects.get_or_create(name="Atendimento")[0])
    return u


@pytest.mark.parametrize("f", frases(), ids=lambda f: f["texto"][:40])
def test_frases_offline(f):
    obtido = avaliar_offline(f["texto"])
    assert {c: obtido.get(c) for c in f["esperado"]} == f["esperado"]


def test_relatorio_100pct():
    r = relatorio(avaliar_offline)
    assert r["frases_ok"] == r["frases"]


def test_vendas_com_auditoria(synced, admin):
    r = processar(usuario=admin, texto="Como foram as vendas nos últimos 7 dias?")
    assert "faturamento" in r["resposta"] and r["provedor"] == "offline"
    assert ChamadaFerramenta.objects.get().ferramenta == "relatorio_vendas"


def test_papel_bloqueia_ferramenta(synced, atendente, db):
    r = processar(usuario=atendente, texto="faturamento do mês")
    assert "permissão" in r["resposta"]
    with pytest.raises(FerramentaNegada):
        obter("relatorio_vendas", "atendente")
    sem_papel = User.objects.create_user("x", password="x", is_staff=True)
    assert "permissão" in processar(usuario=sem_papel, texto="Tem toner 58A?")["resposta"]


def test_sessao_de_outro_usuario(synced, admin, atendente):
    r = processar(usuario=admin, texto="oi")
    with pytest.raises(SessaoInvalida):
        processar(usuario=atendente, texto="oi", sessao_id=r["sessao_id"])


def test_validacao_schema():
    f = obter("relatorio_vendas", "admin")
    with pytest.raises(ArgumentoInvalido):
        validar_args(f, {"dias": "sete"})
    with pytest.raises(ArgumentoInvalido):
        validar_args(f, {"dias": 9999})
    assert validar_args(f, {"dias": 7, "inventado": 1}) == {"dias": 7}


def test_mascaramento():
    t, mapa = mascarar("cliente ana@x.com fone (11) 98765-4321 cpf 123.456.789-09")
    assert "@" not in t and "98765" not in t and "123.456" not in t
    assert restaurar(t, mapa).startswith("cliente ana@x.com")


def test_propoe_confirmar_pedido_e_pessoa_confirma(synced, atendente):
    atendente.user_permissions.add(*__import__("django.contrib.auth.models", fromlist=["Permission"]).Permission.objects.filter(codename="change_order"))
    atendente = User.objects.get(pk=atendente.pk)
    p = Product.objects.get(sku="TON-CF258A")
    o = place_order([CartLine(p.id, 1)], {"customer_name": "A", "customer_email": "a@x.t", "customer_phone": "1"})
    r = processar(usuario=atendente, texto=f"confirmar {o.number} com venda V000999")
    assert len(r["propostas"]) == 1
    o.refresh_from_db()
    assert o.status == Order.Status.PENDING  # o agente NÃO gravou
    prop = confirmar(usuario=atendente, proposta=r["propostas"][0])
    o.refresh_from_db()
    assert prop.status == "confirmada" and o.status == Order.Status.CONFIRMED and o.erp_reference == "V000999"
    with pytest.raises(PropostaErro):
        confirmar(usuario=atendente, proposta=prop)  # não confirma duas vezes


def test_atendente_nao_confirma_sincronizacao(synced, admin, atendente):
    r = processar(usuario=admin, texto="pode sincronizar agora?")
    prop = r["propostas"][0]
    with pytest.raises(PropostaErro):
        confirmar(usuario=atendente, proposta=prop)
    assert rejeitar(usuario=admin, proposta=prop).status == "rejeitada"


def test_fallback_quando_llm_falha(synced, admin, settings, monkeypatch):
    from apps.agents import orquestrador

    class Quebrado:
        nome, modelo = "claude", "x"
        uso = __import__("apps.agents.provedores", fromlist=["Uso"]).Uso()

        def executar(self, *a):
            raise TimeoutError("lento")

    settings.AGENT = {**settings.AGENT, "PROVIDER": "claude"}
    monkeypatch.setitem(orquestrador.FABRICAS, "claude", Quebrado)
    r = processar(usuario=admin, texto="Quais produtos estão acabando?")
    assert r["provedor"] == "offline" and "atenção" in r["resposta"].lower() or "estoque" in r["resposta"].lower()


def test_painel_agente(client, synced, admin):
    client.force_login(admin)
    r = client.post("/painel/assistente/perguntar/", {"message": "pode sincronizar agora?"})
    data = r.json()
    assert data["proposals"] and data["steps"] == ["Preparou sincronização"]
    pid = data["proposals"][0]["id"]
    d = client.post(f"/painel/assistente/proposta/{pid}/confirmar/", HTTP_X_REQUESTED_WITH="fetch").json()
    assert d["status"] == "confirmada"
    assert client.get("/painel/assistente/").status_code == 200
    assert PropostaAgente.objects.get(pk=pid).decidido_por == admin
