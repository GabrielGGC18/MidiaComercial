from django.contrib import admin

from .models import ChamadaFerramenta, PropostaAgente, SessaoAgente


@admin.register(SessaoAgente)
class SessaoAdmin(admin.ModelAdmin):
    list_display = ["id", "usuario", "provedor", "turnos", "passos", "tokens_entrada", "tokens_saida", "fallback", "atualizado_em"]
    list_filter = ["provedor"]


@admin.register(PropostaAgente)
class PropostaAdmin(admin.ModelAdmin):
    list_display = ["id", "tipo", "resumo", "status", "criado_por", "decidido_por", "criado_em"]
    list_filter = ["tipo", "status"]


@admin.register(ChamadaFerramenta)
class ChamadaAdmin(admin.ModelAdmin):
    list_display = ["ferramenta", "usuario", "ok", "duracao_ms", "criado_em"]
    list_filter = ["ferramenta", "ok"]
