from sqlalchemy import Column, String, Integer, ForeignKey, Date, Text, Numeric, Boolean, DateTime
from sqlalchemy.orm import relationship

from .base import BaseModel
from config import CONTRACT_STATUSES


class Contract(BaseModel):
    __tablename__ = 'contracts'

    contract_no = Column(String(50), nullable=False, unique=True)
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=False)
    sales_person_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    title = Column(String(200), nullable=False)
    amount = Column(Numeric(18, 2), default=0, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(String(50), default='DRAFT')
    payment_method = Column(String(100))
    product_description = Column(Text)
    special_terms = Column(Text)
    remarks = Column(Text)

    submitted_at = Column(DateTime)
    duplicate_checked_at = Column(DateTime)
    duplicate_check_result = Column(Text)
    is_duplicate = Column(Boolean, default=False)
    reviewer_id = Column(Integer, ForeignKey('users.id'))
    reviewed_at = Column(DateTime)
    review_comments = Column(Text)
    signed_at = Column(DateTime)

    customer = relationship('Customer', back_populates='contracts')
    sales_person = relationship('User', back_populates='contracts')
    reviewer = relationship('User', foreign_keys=[reviewer_id])
    after_sales = relationship('AfterSalesService', back_populates='contract')

    @property
    def status_name(self):
        return CONTRACT_STATUSES.get(self.status, self.status)

    def can_submit(self):
        return self.status in ['DRAFT', 'REJECTED']

    def can_approve(self):
        return self.status in ['PENDING_REVIEW']

    def is_expired(self):
        from datetime import date
        return self.end_date < date.today()

    def get_days_until_expiry(self):
        from datetime import date
        if self.is_expired():
            return 0
        delta = self.end_date - date.today()
        return delta.days

    def __repr__(self):
        return f'<Contract {self.contract_no} - {self.status_name}>'
