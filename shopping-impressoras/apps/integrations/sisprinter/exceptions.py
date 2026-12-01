class IntegrationError(Exception):
    """Erro genérico da integração."""


class AdapterUnavailable(IntegrationError):
    """Origem indisponível (rede, ERP fora do ar). Deve gerar retry, não perda de dados."""


class AdapterNotConfigured(IntegrationError):
    """Adapter escolhido sem credenciais/homologação."""


class WriteDisabled(IntegrationError):
    """Tentativa de escrita no ERP com a escrita desligada."""
