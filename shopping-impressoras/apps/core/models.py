from django.db import models


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


def money_field(**kw):
    return models.DecimalField(max_digits=12, decimal_places=2, **kw)


def qty_field(**kw):
    """Quantidades podem ser fracionárias (metro, litro): Decimal, nunca float."""
    return models.DecimalField(max_digits=12, decimal_places=3, **kw)
