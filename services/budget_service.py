from datetime import date, datetime
from typing import List, Optional, Dict, Any
from decimal import Decimal
import uuid

from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from models import Budget, ExpenseReport, User, SalesRegion
from config import BUDGET_STATUSES, EXPENSE_STATUSES


class BudgetService:
    def __init__(self, session: Session):
        self.session = session

    def create_budget(self, budget_data: Dict[str, Any]) -> Budget:
        budget = Budget(
            region_id=budget_data.get('region_id'),
            year=budget_data.get('year', date.today().year),
            quarter=budget_data.get('quarter', self._get_current_quarter()),
            total_amount=Decimal(str(budget_data.get('total_amount', 0))),
            used_amount=Decimal('0'),
            frozen_amount=Decimal('0'),
            status='ALLOCATED',
            remarks=budget_data.get('remarks'),
        )
        self.session.add(budget)
        self.session.commit()
        return budget

    def _get_current_quarter(self) -> int:
        month = date.today().month
        if month <= 3:
            return 1
        elif month <= 6:
            return 2
        elif month <= 9:
            return 3
        else:
            return 4

    def get_budget_by_region_period(self, region_id: int, year: int, quarter: int) -> Optional[Budget]:
        return self.session.query(Budget).filter(
            Budget.region_id == region_id,
            Budget.year == year,
            Budget.quarter == quarter,
        ).first()

    def get_current_budget(self, region_id: int) -> Optional[Budget]:
        today = date.today()
        return self.get_budget_by_region_period(region_id, today.year, self._get_current_quarter())

    def freeze_budget(self, region_id: int, amount: Decimal) -> bool:
        budget = self.get_current_budget(region_id)
        if not budget:
            return False

        if budget.freeze_amount(amount):
            self.session.commit()
            return True
        return False

    def unfreeze_budget(self, region_id: int, amount: Decimal) -> bool:
        budget = self.get_current_budget(region_id)
        if not budget:
            return False

        if budget.unfreeze_amount(amount):
            self.session.commit()
            return True
        return False

    def use_budget(self, region_id: int, amount: Decimal) -> bool:
        budget = self.get_current_budget(region_id)
        if not budget:
            return False

        if budget.use_amount(amount):
            self.session.commit()
            return True
        return False

    def check_available_budget(self, region_id: int, amount: Decimal) -> bool:
        budget = self.get_current_budget(region_id)
        if not budget:
            return False
        return budget.can_allocate(amount)

    def get_all_budgets(self) -> List[Budget]:
        return self.session.query(Budget).all()

    def get_budgets_by_region(self, region_id: int) -> List[Budget]:
        return self.session.query(Budget).filter(Budget.region_id == region_id).all()

    def get_budget_summary(self, region_id: int = None) -> Dict[str, Any]:
        query = self.session.query(Budget)
        if region_id:
            query = query.filter(Budget.region_id == region_id)

        budgets = query.all()
        total_allocated = sum(b.total_amount for b in budgets)
        total_used = sum(b.used_amount for b in budgets)
        total_frozen = sum(b.frozen_amount for b in budgets)
        total_available = total_allocated - total_used - total_frozen

        return {
            'total_allocated': total_allocated,
            'total_used': total_used,
            'total_frozen': total_frozen,
            'total_available': total_available,
            'usage_rate': (total_used / total_allocated * 100) if total_allocated > 0 else 0,
            'budget_count': len(budgets),
        }


class ExpenseService:
    def __init__(self, session: Session):
        self.session = session

    def _generate_report_no(self) -> str:
        today = date.today()
        date_str = today.strftime('%Y%m%d')
        uuid_str = str(uuid.uuid4())[:8].upper()
        return f'EXP-{date_str}-{uuid_str}'

    def submit_expense(self, expense_data: Dict[str, Any]) -> Dict[str, Any]:
        submitter_id = expense_data.get('submitter_id')
        amount = Decimal(str(expense_data.get('amount', 0)))

        submitter = self.session.query(User).filter(User.id == submitter_id).first()
        if not submitter:
            return {'success': False, 'message': '提交人不存在'}

        region_id = submitter.region_id
        if not region_id:
            return {'success': False, 'message': '提交人未分配销售区域'}

        budget_service = BudgetService(self.session)

        if not budget_service.check_available_budget(region_id, amount):
            budget = budget_service.get_current_budget(region_id)
            available = budget.available_amount if budget else Decimal('0')
            return {
                'success': False,
                'message': f'预算不足！可用预算: ¥{available:,.2f}, 申请金额: ¥{amount:,.2f}',
                'available': float(available),
                'requested': float(amount),
            }

        if not budget_service.freeze_budget(region_id, amount):
            return {'success': False, 'message': '预算冻结失败'}

        try:
            expense = ExpenseReport(
                report_no=self._generate_report_no(),
                submitter_id=submitter_id,
                budget_id=budget_service.get_current_budget(region_id).id if budget_service.get_current_budget(region_id) else None,
                expense_type=expense_data.get('expense_type'),
                amount=amount,
                description=expense_data.get('description'),
                expense_date=expense_data.get('expense_date', date.today()),
                status='SUBMITTED',
                attachments=expense_data.get('attachments'),
                submitted_at=datetime.now(),
            )
            self.session.add(expense)
            self.session.commit()

            return {
                'success': True,
                'message': '报销申请已提交，预算已冻结',
                'expense_id': expense.id,
                'report_no': expense.report_no,
            }
        except Exception as e:
            budget_service.unfreeze_budget(region_id, amount)
            self.session.rollback()
            return {'success': False, 'message': f'提交失败: {str(e)}'}

    def approve_expense(self, expense_id: int, reviewer_id: int, approved: bool, comments: str = None) -> Dict[str, Any]:
        expense = self.session.query(ExpenseReport).filter(ExpenseReport.id == expense_id).first()
        if not expense:
            return {'success': False, 'message': '报销单不存在'}

        if expense.status not in ['SUBMITTED', 'PENDING_APPROVAL']:
            return {'success': False, 'message': f'当前状态{expense.status_name}无法审批'}

        submitter = self.session.query(User).filter(User.id == expense.submitter_id).first()
        region_id = submitter.region_id if submitter else None

        budget_service = BudgetService(self.session)

        expense.reviewer_id = reviewer_id
        expense.reviewed_at = datetime.now()
        expense.review_comments = comments

        if approved:
            expense.status = 'APPROVED'

            if region_id:
                budget_service.unfreeze_budget(region_id, expense.amount)
                budget_service.use_budget(region_id, expense.amount)

            self.session.commit()
            return {
                'success': True,
                'message': '报销已批准，预算已扣减',
                'expense_id': expense.id,
                'new_status': expense.status_name,
            }
        else:
            expense.status = 'REJECTED'

            if region_id:
                budget_service.unfreeze_budget(region_id, expense.amount)

            self.session.commit()
            return {
                'success': True,
                'message': '报销已拒绝，预算冻结已解除',
                'expense_id': expense.id,
                'new_status': expense.status_name,
            }

    def mark_as_paid(self, expense_id: int, paid_amount: Decimal = None) -> Dict[str, Any]:
        expense = self.session.query(ExpenseReport).filter(ExpenseReport.id == expense_id).first()
        if not expense:
            return {'success': False, 'message': '报销单不存在'}

        if expense.status != 'APPROVED':
            return {'success': False, 'message': f'当前状态{expense.status_name}无法标记为已付款'}

        expense.status = 'PAID'
        expense.paid_at = datetime.now()
        expense.paid_amount = paid_amount if paid_amount else expense.amount

        self.session.commit()
        return {
            'success': True,
            'message': '报销已标记为已付款',
            'expense_id': expense.id,
            'paid_amount': float(expense.paid_amount),
        }

    def get_expense_by_id(self, expense_id: int) -> Optional[ExpenseReport]:
        return self.session.query(ExpenseReport).filter(ExpenseReport.id == expense_id).first()

    def get_expenses_by_submitter(self, submitter_id: int) -> List[ExpenseReport]:
        return self.session.query(ExpenseReport).filter(
            ExpenseReport.submitter_id == submitter_id
        ).order_by(ExpenseReport.created_at.desc()).all()

    def get_expenses_by_status(self, status: str) -> List[ExpenseReport]:
        return self.session.query(ExpenseReport).filter(
            ExpenseReport.status == status
        ).order_by(ExpenseReport.created_at.desc()).all()

    def get_pending_approval_expenses(self) -> List[ExpenseReport]:
        return self.session.query(ExpenseReport).filter(
            ExpenseReport.status.in_(['SUBMITTED', 'PENDING_APPROVAL'])
        ).order_by(ExpenseReport.created_at).all()

    def get_expense_summary(self, start_date: date = None, end_date: date = None) -> Dict[str, Any]:
        query = self.session.query(ExpenseReport)

        if start_date:
            query = query.filter(ExpenseReport.expense_date >= start_date)
        if end_date:
            query = query.filter(ExpenseReport.expense_date <= end_date)

        expenses = query.all()

        total_amount = sum(e.amount for e in expenses)
        paid_amount = sum(e.paid_amount for e in expenses if e.status == 'PAID')
        approved_amount = sum(e.amount for e in expenses if e.status == 'APPROVED')
        pending_amount = sum(e.amount for e in expenses if e.status in ['SUBMITTED', 'PENDING_APPROVAL'])

        status_counts = {}
        for e in expenses:
            status_name = e.status_name
            status_counts[status_name] = status_counts.get(status_name, 0) + 1

        return {
            'total_count': len(expenses),
            'total_amount': float(total_amount),
            'paid_amount': float(paid_amount),
            'approved_amount': float(approved_amount),
            'pending_amount': float(pending_amount),
            'status_counts': status_counts,
        }
