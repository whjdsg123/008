from django import forms
from .models import Budget, ExpenseClaim, ExpenseItem


class BudgetForm(forms.ModelForm):
    class Meta:
        model = Budget
        fields = [
            'sales_region', 'period', 'category', 'name',
            'total_amount', 'description', 'remarks'
        ]


class ExpenseClaimForm(forms.ModelForm):
    class Meta:
        model = ExpenseClaim
        fields = [
            'title', 'sales_region', 'budget', 'category',
            'total_amount', 'expense_date', 'description',
            'bank_account', 'bank_name', 'account_name',
            'attachments', 'remarks'
        ]


class ExpenseItemForm(forms.ModelForm):
    class Meta:
        model = ExpenseItem
        fields = [
            'category', 'name', 'description', 'expense_date',
            'quantity', 'unit_price', 'amount', 'invoice_no',
            'invoice_type', 'attachments', 'remarks'
        ]
