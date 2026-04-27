from django import forms
from .models import SalesAchievement


class SalesAchievementForm(forms.ModelForm):
    class Meta:
        model = SalesAchievement
        fields = [
            'title', 'customer', 'contract', 'sales_region',
            'amount', 'achieved_at', 'description', 'products_sold',
            'sales_method', 'competitor_info', 'key_success_factors',
            'attachments', 'remarks'
        ]
