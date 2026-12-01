from django import forms

from apps.catalog.models import RentalLead
from apps.orders.models import Order


class CheckoutForm(forms.Form):
    customer_name = forms.CharField(label="Nome completo", max_length=120)
    customer_email = forms.EmailField(label="E-mail")
    customer_phone = forms.CharField(label="WhatsApp / telefone", max_length=30)
    fulfillment = forms.ChoiceField(label="Como prefere receber?", choices=Order.Fulfillment.choices,
                                    widget=forms.RadioSelect, initial=Order.Fulfillment.PICKUP)
    address = forms.CharField(label="Endereço de entrega", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    notes = forms.CharField(label="Observações", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    accept = forms.BooleanField(label="Entendi que o pedido será confirmado pela loja após conferência de estoque.")

    def clean(self):
        data = super().clean()
        if data.get("fulfillment") == Order.Fulfillment.DELIVERY and not data.get("address"):
            self.add_error("address", "Informe o endereço para entrega.")
        return data


class RentalLeadForm(forms.ModelForm):
    accept = forms.BooleanField(label="Autorizo o contato da loja sobre esta proposta (LGPD).")

    class Meta:
        model = RentalLead
        fields = ["plan", "name", "company", "phone", "email", "monthly_pages", "message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 3})}
