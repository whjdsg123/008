from sqlalchemy import Column, String, Integer, ForeignKey, Date, Text, DateTime, Numeric, Boolean
from sqlalchemy.orm import relationship

from .base import BaseModel
from config import LEAD_STATUSES, CUSTOMER_STATUSES


class Lead(BaseModel):
    __tablename__ = 'leads'

    name = Column(String(100), nullable=False)
    phone = Column(String(20))
    email = Column(String(100))
    company = Column(String(200))
    position = Column(String(100))
    address = Column(String(500))
    source = Column(String(100))
    status = Column(String(50), default='NEW')
    level = Column(String(20), default='NORMAL')
    expected_amount = Column(Numeric(18, 2), default=0)
    sales_person_id = Column(Integer, ForeignKey('users.id'))
    last_contact_date = Column(Date)
    next_follow_date = Column(Date)
    remarks = Column(Text)
    is_converted = Column(Boolean, default=False)
    converted_customer_id = Column(Integer, ForeignKey('customers.id'))

    sales_person = relationship('User', back_populates='leads')
    converted_customer = relationship('Customer', foreign_keys=[converted_customer_id], back_populates='from_lead')
    follow_ups = relationship('FollowUpRecord', back_populates='lead')

    @property
    def status_name(self):
        return LEAD_STATUSES.get(self.status, self.status)

    def can_convert(self):
        return self.status in ['QUALIFIED'] and not self.is_converted

    def __repr__(self):
        return f'<Lead {self.name} - {self.status_name}>'


class Customer(BaseModel):
    __tablename__ = 'customers'

    name = Column(String(100), nullable=False)
    phone = Column(String(20))
    email = Column(String(100))
    company = Column(String(200))
    position = Column(String(100))
    address = Column(String(500))
    birthday = Column(Date)
    status = Column(String(50), default='POTENTIAL')
    level = Column(String(20), default='NORMAL')
    credit_rating = Column(String(20), default='A')
    total_amount = Column(Numeric(18, 2), default=0)
    total_orders = Column(Integer, default=0)
    sales_person_id = Column(Integer, ForeignKey('users.id'))
    last_contact_date = Column(Date)
    next_follow_date = Column(Date)
    remarks = Column(Text)
    is_vip = Column(Boolean, default=False)

    sales_person = relationship('User', back_populates='customers')
    from_lead = relationship('Lead', foreign_keys='Lead.converted_customer_id', back_populates='converted_customer')
    follow_ups = relationship('FollowUpRecord', back_populates='customer')
    contracts = relationship('Contract', back_populates='customer')
    after_sales = relationship('AfterSalesService', back_populates='customer')

    @property
    def status_name(self):
        return CUSTOMER_STATUSES.get(self.status, self.status)

    def __repr__(self):
        return f'<Customer {self.name} - {self.status_name}>'


class FollowUpRecord(BaseModel):
    __tablename__ = 'follow_up_records'

    lead_id = Column(Integer, ForeignKey('leads.id'))
    customer_id = Column(Integer, ForeignKey('customers.id'))
    contact_date = Column(Date, nullable=False)
    contact_way = Column(String(50))
    content = Column(Text, nullable=False)
    result = Column(String(500))
    next_follow_date = Column(Date)
    sales_person_id = Column(Integer, ForeignKey('users.id'))
    is_important = Column(Boolean, default=False)
    attachments = Column(Text)

    lead = relationship('Lead', back_populates='follow_ups')
    customer = relationship('Customer', back_populates='follow_ups')

    def __repr__(self):
        return f'<FollowUpRecord ID:{self.id} - {self.contact_date}>'


class AfterSalesService(BaseModel):
    __tablename__ = 'after_sales_services'

    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=False)
    contract_id = Column(Integer, ForeignKey('contracts.id'))
    service_type = Column(String(100))
    service_date = Column(Date, nullable=False)
    service_content = Column(Text, nullable=False)
    service_person = Column(String(100))
    result = Column(String(500))
    satisfaction = Column(Integer, default=5)
    remarks = Column(Text)
    is_resolved = Column(Boolean, default=True)

    customer = relationship('Customer', back_populates='after_sales')
    contract = relationship('Contract', back_populates='after_sales')

    def __repr__(self):
        return f'<AfterSalesService ID:{self.id} - {self.service_type}>'
