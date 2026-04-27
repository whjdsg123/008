from sqlalchemy import Column, String, Integer, ForeignKey, Date, Text, Boolean, DateTime
from sqlalchemy.orm import relationship

from .base import BaseModel
from config import TASK_STATUSES


class Message(BaseModel):
    __tablename__ = 'messages'

    sender_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    receiver_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    read_at = Column(DateTime)
    message_type = Column(String(50), default='SYSTEM')
    related_type = Column(String(50))
    related_id = Column(Integer)

    sender = relationship('User', foreign_keys=[sender_id], back_populates='messages_sent')
    receiver = relationship('User', foreign_keys=[receiver_id], back_populates='messages_received')

    def mark_as_read(self):
        self.is_read = True
        from datetime import datetime
        self.read_at = datetime.now()

    def __repr__(self):
        return f'<Message {self.title} - {self.message_type}>'


class Notification(BaseModel):
    __tablename__ = 'notifications'

    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    notification_type = Column(String(50), nullable=False)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    read_at = Column(DateTime)
    related_type = Column(String(50))
    related_id = Column(Integer)
    scheduled_send_time = Column(DateTime)
    actual_send_time = Column(DateTime)
    is_sent = Column(Boolean, default=False)

    def mark_as_read(self):
        self.is_read = True
        from datetime import datetime
        self.read_at = datetime.now()

    def mark_as_sent(self):
        self.is_sent = True
        from datetime import datetime
        self.actual_send_time = datetime.now()

    def __repr__(self):
        return f'<Notification {self.title} - {self.notification_type}>'


class Task(BaseModel):
    __tablename__ = 'tasks'

    assignee_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    creator_id = Column(Integer, ForeignKey('users.id'))
    title = Column(String(200), nullable=False)
    description = Column(Text)
    priority = Column(String(20), default='NORMAL')
    status = Column(String(50), default='PENDING')
    due_date = Column(Date)
    completed_at = Column(DateTime)

    related_type = Column(String(50))
    related_id = Column(Integer)

    assignee = relationship('User', back_populates='tasks')
    creator = relationship('User', foreign_keys=[creator_id])

    @property
    def status_name(self):
        return TASK_STATUSES.get(self.status, self.status)

    @property
    def assignee_email(self):
        return self.assignee.email if self.assignee else None

    def is_overdue(self):
        from datetime import date
        if self.due_date and self.status not in ['COMPLETED']:
            return self.due_date < date.today()
        return False

    def can_complete(self):
        return self.status in ['PENDING', 'IN_PROGRESS', 'OVERDUE']

    def __repr__(self):
        return f'<Task {self.title} - {self.status_name}>'
