"""Estado do agente no banco: sessão (memória curta), propostas pendentes e auditoria.

As pausas para uma pessoa confirmar NÃO ficam em memória: são PropostaAgente pendentes,
que sobrevivem a reinício do servidor e troca de aparelho.
"""
from django.conf import settings
from django.db import models


class SessaoAgente(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sessoes_agente")
    provedor = models.CharField(max_length=20, default="offline")
    modelo = models.CharField(max_length=60, blank=True)
    historico = models.JSONField(default=list)  # falas MASCARADAS (sem dado pessoal)
    turnos = models.PositiveSmallIntegerField(default=0)
    passos = models.PositiveSmallIntegerField(default=0)
    tokens_entrada = models.PositiveIntegerField(default=0)
    tokens_saida = models.PositiveIntegerField(default=0)
    duracao_ms = models.PositiveIntegerField(default=0)
    fallback = models.CharField(max_length=200, blank=True, help_text="Erro do LLM que levou ao offline")
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-atualizado_em"]
        verbose_name = "sessão do agente"
        verbose_name_plural = "sessões do agente"


class PropostaAgente(models.Model):
    """O agente nunca grava dado de negócio: ele PROPÕE e uma pessoa confirma no painel."""

    class Tipo(models.TextChoices):
        CONFIRMAR_PEDIDO = "conf_pedido", "Confirmar pedido online"
        CANCELAR_PEDIDO = "canc_pedido", "Cancelar pedido online"
        LEAD_ALUGUEL = "lead_aluguel", "Atualizar proposta de aluguel"
        SINCRONIZAR = "sincronizar", "Sincronizar com o SisPrinter"

    class Status(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        CONFIRMADA = "confirmada", "Confirmada"
        REJEITADA = "rejeitada", "Rejeitada"
        FALHOU = "falhou", "Falhou"

    sessao = models.ForeignKey(SessaoAgente, null=True, on_delete=models.SET_NULL, related_name="propostas")
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    tipo = models.CharField(max_length=15, choices=Tipo.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDENTE, db_index=True)
    resumo = models.CharField(max_length=200)
    dados = models.JSONField(default=dict)
    campos_incertos = models.JSONField(default=list)
    motivos = models.JSONField(default=list)
    decidido_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decidido_em = models.DateTimeField(null=True, blank=True)
    resultado = models.CharField(max_length=200, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]
        verbose_name = "proposta do agente"
        verbose_name_plural = "propostas do agente"


class ChamadaFerramenta(models.Model):
    """Auditoria: cada ferramenta chamada, com entrada mascarada e resumo da saída."""

    sessao = models.ForeignKey(SessaoAgente, on_delete=models.CASCADE, related_name="chamadas")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    ferramenta = models.CharField(max_length=60)
    entrada = models.JSONField(default=dict)
    saida_resumo = models.CharField(max_length=300, blank=True)
    ok = models.BooleanField(default=True)
    duracao_ms = models.PositiveIntegerField(default=0)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]
