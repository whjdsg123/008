from sqlalchemy import Column, String, Integer, ForeignKey, Date, Text, Numeric, Boolean, DateTime
from sqlalchemy.orm import relationship

from .base import BaseModel
from config import BUDGET_STATUSES, EXPENSE_STATUSES


class Budget(BaseModel):
    __tablename__ = 'budgets'

    region_id = Column(Integer, ForeignKey('sales_regions.id'), nullable=False)
    year = Column(Integer, nullable=False)
    quarter = Column(Integer, nullable=False)
    total_amount = Column(Numeric(18, 2), default=0, nullable=False)
    used_amount = Column(Numeric(18, 2), default=0)
    frozen_amount = Column(Numeric(18, 2), default=0)
    status = Column(String(50), default='ALLOCATED')
    remarks = Column(Text)

    region = relationship('SalesRegion', back_populates='budgets')
    expenses = relationship('ExpenseReport', back_populates='budget')

    @property
    def status_name(self):
        return BUDGET_STATUSES.get(self.status, self.status)

    @property
    def remaining_amount(self):
        return self.total_amount - self.used_amount

    @property
    def available_amount(self):
        return self.total_amount - self.used_amount - self.frozen_amount

    def can_allocate(self, amount):
        return self.available_amount >= amount and self.status != 'EXHAUSTED'

    def freeze_amount(self, amount):
        if not self.can_allocate(amount):
            return False
        self.frozen_amount += amount
        return True

    def unfreeze_amount(self, amount):
        if self.frozen_amount >= amount:
            self.frozen_amount -= amount
            return True
        return False

    def use_amount(self, amount):
        if self.available_amount >= amount:
            self.used_amount += amount
            if self.remaining_amount <= 0:
                self.status = 'EXHAUSTED'
            return True
        return False

    def __repr__(self):
        return f'<Budget {self.region.name} - {self.year}Q{self.quarter}>'


class ExpenseReport(BaseModel):
    __tablename__ = 'expense_reports'

    report_no = Column(String(50), nullable=False, unique=True)
    submitter_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    budget_id = Column(Integer, ForeignKey('budgets.id'))
    expense_type = Column(String(100))
    amount = Column(Numeric(18, 2), default=0, nullable=False)
    description = Column(Text, nullable=False)
    expense_date = Column(Date, nullable=False)
    status = Column(String(50), default='SUBMITTED')
    attachments = Column(Text)

    submitted_at = Column(DateTime)
    reviewer_id = Column(Integer, ForeignKey('users.id'))
    reviewed_at = Column(DateTime)
    review_comments = Column(Text)
    paid_at = Column(DateTime)
    paid_amount = Column(Numeric(18, 2), default=0)

    submitter = relationship('User', back_populates='expense_reports')
    budget = relationship('Budget', back_populates='expenses')
    reviewer = relationship('User', foreign_keys=[reviewer_id])

    @property
    def status_name(self):
        return EXPENSE_STATUSES.get(self.status, self.status)

    def can_approve(self):
        return self.status in ['PENDING_APPROVAL']

    def __repr__(self):
        return f'<ExpenseReport {self.report_no} - ¥{self.amount}>'
