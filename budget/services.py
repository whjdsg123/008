from decimal import Decimal
from django.utils import timezone
from django.db import transaction
from django.db.models import Sum
from budget.models import Budget, BudgetPeriod, BudgetFreezeLog, ExpenseClaim
from crm.models import Contract
from sales.models import SalesAchievement
from core.models import SalesRegion, User


class BudgetContractLinkService:
    
    @staticmethod
    def get_active_budget_for_region(region, category=None):
        active_period = BudgetPeriod.objects.filter(is_active=True).first()
        if not active_period:
            return None
        
        budget_qs = Budget.objects.filter(
            sales_region=region,
            period=active_period,
            status=Budget.Status.APPROVED
        )
        
        if category:
            budget_qs = budget_qs.filter(category=category)
        
        return budget_qs.first()
    
    @staticmethod
    def get_active_budgets_for_region(region):
        active_period = BudgetPeriod.objects.filter(is_active=True).first()
        if not active_period:
            return []
        
        return list(Budget.objects.filter(
            sales_region=region,
            period=active_period,
            status=Budget.Status.APPROVED
        ))
    
    @staticmethod
    def validate_contract_against_budget(contract):
        if not contract.amount or contract.amount <= 0:
            return {
                'valid': True,
                'message': '合同金额为0，无需校验预算',
                'warnings': []
            }
        
        warnings = []
        
        if not contract.sales_region:
            return {
                'valid': False,
                'message': '合同未关联销售区域，无法校验预算',
                'warnings': []
            }
        
        active_period = BudgetPeriod.objects.filter(is_active=True).first()
        if not active_period:
            warnings.append('当前没有活跃的预算周期，跳过预算校验')
            return {
                'valid': True,
                'message': '无活跃预算周期',
                'warnings': warnings
            }
        
        region_budgets = Budget.objects.filter(
            sales_region=contract.sales_region,
            period=active_period,
            status=Budget.Status.APPROVED
        )
        
        if not region_budgets.exists():
            return {
                'valid': False,
                'message': f'销售区域 "{contract.sales_region.name}" 在当前预算周期内没有可用预算',
                'warnings': []
            }
        
        total_remaining = sum(b.remaining_amount for b in region_budgets)
        total_budget = sum(b.total_amount for b in region_budgets)
        
        if contract.amount > total_remaining:
            deficit = contract.amount - total_remaining
            return {
                'valid': False,
                'message': f'合同金额超过区域可用预算。合同金额: {contract.amount}，可用预算: {total_remaining}，超出: {deficit}',
                'total_budget': total_budget,
                'total_used': sum(b.used_amount for b in region_budgets),
                'total_frozen': sum(b.frozen_amount for b in region_budgets),
                'total_remaining': total_remaining,
                'contract_amount': contract.amount,
                'deficit': deficit,
                'warnings': []
            }
        
        budget_usage_percent = (sum(b.used_amount for b in region_budgets) / total_budget * 100) if total_budget > 0 else 0
        
        if budget_usage_percent >= 80:
            warnings.append(f'区域预算已使用 {budget_usage_percent:.1f}%，请注意控制支出')
        
        return {
            'valid': True,
            'message': '预算校验通过',
            'total_budget': total_budget,
            'total_used': sum(b.used_amount for b in region_budgets),
            'total_frozen': sum(b.frozen_amount for b in region_budgets),
            'total_remaining': total_remaining,
            'contract_amount': contract.amount,
            'warnings': warnings
        }
    
    @staticmethod
    @transaction.atomic
    def freeze_budget_for_contract(contract, reason=None, user=None):
        validation = BudgetContractLinkService.validate_contract_against_budget(contract)
        
        if not validation['valid']:
            raise ValueError(validation['message'])
        
        if not contract.sales_region:
            raise ValueError('合同未关联销售区域')
        
        active_period = BudgetPeriod.objects.filter(is_active=True).first()
        if not active_period:
            return {'success': True, 'message': '无活跃预算周期，无需冻结'}
        
        region_budgets = Budget.objects.filter(
            sales_region=contract.sales_region,
            period=active_period,
            status=Budget.Status.APPROVED
        ).order_by('category')
        
        remaining_amount = contract.amount
        freeze_logs = []
        
        for budget in region_budgets:
            if remaining_amount <= 0:
                break
            
            if budget.remaining_amount <= 0:
                continue
            
            freeze_amount = min(remaining_amount, budget.remaining_amount)
            
            before_frozen = budget.frozen_amount
            after_frozen = budget.frozen_amount + freeze_amount
            before_used = budget.used_amount
            after_used = budget.used_amount
            
            budget.frozen_amount = after_frozen
            budget.save(update_fields=['frozen_amount', 'updated_at'])
            
            freeze_log = BudgetFreezeLog.objects.create(
                budget=budget,
                action=BudgetFreezeLog.Action.FREEZE,
                amount=freeze_amount,
                before_frozen=before_frozen,
                after_frozen=after_frozen,
                before_used=before_used,
                after_used=after_used,
                reason=reason or f'合同冻结: {contract.name}',
                operator=user
            )
            freeze_logs.append(freeze_log)
            
            remaining_amount -= freeze_amount
        
        if remaining_amount > 0:
            raise ValueError(f'预算冻结失败，仍有 {remaining_amount} 未冻结')
        
        return {
            'success': True,
            'message': f'成功冻结预算 {contract.amount}',
            'freeze_logs': freeze_logs
        }
    
    @staticmethod
    @transaction.atomic
    def unfreeze_budget_for_contract(contract, reason=None, user=None):
        active_period = BudgetPeriod.objects.filter(is_active=True).first()
        if not active_period:
            return {'success': True, 'message': '无活跃预算周期'}
        
        freeze_logs = BudgetFreezeLog.objects.filter(
            budget__sales_region=contract.sales_region,
            budget__period=active_period,
            action=BudgetFreezeLog.Action.FREEZE
        ).select_related('budget')
        
        for log in freeze_logs:
            if '合同冻结' in log.reason and contract.name in log.reason:
                budget = log.budget
                before_frozen = budget.frozen_amount
                after_frozen = max(0, budget.frozen_amount - log.amount)
                
                budget.frozen_amount = after_frozen
                budget.save(update_fields=['frozen_amount', 'updated_at'])
                
                BudgetFreezeLog.objects.create(
                    budget=budget,
                    action=BudgetFreezeLog.Action.UNFREEZE,
                    amount=log.amount,
                    before_frozen=before_frozen,
                    after_frozen=after_frozen,
                    before_used=budget.used_amount,
                    after_used=budget.used_amount,
                    reason=reason or f'解除合同冻结: {contract.name}',
                    operator=user
                )
        
        return {'success': True, 'message': '预算已解冻'}
    
    @staticmethod
    @transaction.atomic
    def use_budget_for_contract(contract, reason=None, user=None):
        if not contract.sales_region:
            raise ValueError('合同未关联销售区域')
        
        active_period = BudgetPeriod.objects.filter(is_active=True).first()
        if not active_period:
            return {'success': True, 'message': '无活跃预算周期'}
        
        region_budgets = Budget.objects.filter(
            sales_region=contract.sales_region,
            period=active_period,
            status=Budget.Status.APPROVED
        )
        
        remaining_amount = contract.amount
        use_logs = []
        
        for budget in region_budgets:
            if remaining_amount <= 0:
                break
            
            available_amount = budget.frozen_amount + budget.remaining_amount
            if available_amount <= 0:
                continue
            
            use_amount = min(remaining_amount, available_amount)
            
            before_frozen = budget.frozen_amount
            before_used = budget.used_amount
            
            if budget.frozen_amount >= use_amount:
                budget.frozen_amount -= use_amount
                budget.used_amount += use_amount
            else:
                from_frozen = budget.frozen_amount
                from_remaining = use_amount - from_frozen
                
                budget.frozen_amount = 0
                budget.used_amount += use_amount
            
            after_frozen = budget.frozen_amount
            after_used = budget.used_amount
            
            budget.save(update_fields=['frozen_amount', 'used_amount', 'updated_at'])
            
            use_log = BudgetFreezeLog.objects.create(
                budget=budget,
                action=BudgetFreezeLog.Action.USE,
                amount=use_amount,
                before_frozen=before_frozen,
                after_frozen=after_frozen,
                before_used=before_used,
                after_used=after_used,
                reason=reason or f'合同执行: {contract.name}',
                operator=user
            )
            use_logs.append(use_log)
            
            remaining_amount -= use_amount
        
        if remaining_amount > 0:
            raise ValueError(f'预算使用失败，仍有 {remaining_amount} 未处理')
        
        return {
            'success': True,
            'message': f'成功使用预算 {contract.amount}',
            'use_logs': use_logs
        }
    
    @staticmethod
    def get_region_budget_summary(region):
        active_period = BudgetPeriod.objects.filter(is_active=True).first()
        if not active_period:
            return {
                'has_budget': False,
                'message': '无活跃预算周期'
            }
        
        budgets = Budget.objects.filter(
            sales_region=region,
            period=active_period,
            status=Budget.Status.APPROVED
        )
        
        total_budget = sum(b.total_amount for b in budgets)
        total_used = sum(b.used_amount for b in budgets)
        total_frozen = sum(b.frozen_amount for b in budgets)
        total_remaining = total_budget - total_used - total_frozen
        
        usage_percent = (total_used / total_budget * 100) if total_budget > 0 else 0
        
        return {
            'has_budget': True,
            'period': active_period,
            'total_budget': total_budget,
            'total_used': total_used,
            'total_frozen': total_frozen,
            'total_remaining': total_remaining,
            'usage_percent': usage_percent,
            'is_over_budget': usage_percent >= 100,
            'is_warning': usage_percent >= 80,
            'budget_details': [
                {
                    'budget': b,
                    'category': b.category,
                    'total': b.total_amount,
                    'used': b.used_amount,
                    'frozen': b.frozen_amount,
                    'remaining': b.remaining_amount,
                    'usage_percent': (b.used_amount / b.total_amount * 100) if b.total_amount > 0 else 0
                }
                for b in budgets
            ]
        }
    
    @staticmethod
    def get_contract_budget_impact(contract):
        if not contract.sales_region:
            return None
        
        summary = BudgetContractLinkService.get_region_budget_summary(contract.sales_region)
        
        if not summary['has_budget']:
            return summary
        
        new_used = summary['total_used'] + contract.amount
        new_remaining = summary['total_budget'] - new_used - summary['total_frozen']
        new_usage_percent = (new_used / summary['total_budget'] * 100) if summary['total_budget'] > 0 else 0
        
        return {
            **summary,
            'contract_amount': contract.amount,
            'after_used': new_used,
            'after_remaining': new_remaining,
            'after_usage_percent': new_usage_percent,
            'will_exceed': new_remaining < 0,
            'will_warn': new_usage_percent >= 80
        }
