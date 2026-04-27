from sqlalchemy import Column, String, Integer, ForeignKey, Date, Boolean
from sqlalchemy.orm import relationship

from .base import BaseModel
from config import POSITION_LEVELS


class SalesRegion(BaseModel):
    __tablename__ = 'sales_regions'

    name = Column(String(100), nullable=False, unique=True)
    code = Column(String(50), nullable=False, unique=True)
    description = Column(String(500))
    is_active = Column(Boolean, default=True)

    users = relationship('User', back_populates='region')
    budgets = relationship('Budget', back_populates='region')

    def __repr__(self):
        return f'<SalesRegion {self.name}>'


class User(BaseModel):
    __tablename__ = 'users'

    username = Column(String(50), nullable=False, unique=True)
    password_hash = Column(String(256), nullable=False)
    name = Column(String(100), nullable=False)
    email = Column(String(100))
    phone = Column(String(20))
    position = Column(String(50), default='STAFF')
    position_level = Column(Integer, default=POSITION_LEVELS['STAFF'])
    region_id = Column(Integer, ForeignKey('sales_regions.id'))
    is_active = Column(Boolean, default=True)
    is_director = Column(Boolean, default=False)

    region = relationship('SalesRegion', back_populates='users')
    leads = relationship('Lead', back_populates='sales_person')
    customers = relationship('Customer', back_populates='sales_person')
    contracts = relationship('Contract', back_populates='sales_person')
    expense_reports = relationship('ExpenseReport', back_populates='submitter')
    meeting_reservations = relationship('MeetingReservation', back_populates='organizer')
    messages_sent = relationship('Message', foreign_keys='Message.sender_id', back_populates='sender')
    messages_received = relationship('Message', foreign_keys='Message.receiver_id', back_populates='receiver')
    tasks = relationship('Task', back_populates='assignee')

    @property
    def position_name(self):
        for name, level in POSITION_LEVELS.items():
            if level == self.position_level:
                return name
        return 'STAFF'

    def can_reserve_room(self, room_type):
        from config import MEETING_ROOM_TYPES
        min_level = MEETING_ROOM_TYPES.get(room_type, {}).get('min_level', 0)
        return self.position_level >= min_level

    def __repr__(self):
        return f'<User {self.username} - {self.name}>'
