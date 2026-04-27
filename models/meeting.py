from sqlalchemy import Column, String, Integer, ForeignKey, Date, Time, Text, Boolean, DateTime
from sqlalchemy.orm import relationship

from .base import BaseModel
from config import MEETING_STATUSES, MEETING_ROOM_TYPES


class MeetingRoom(BaseModel):
    __tablename__ = 'meeting_rooms'

    name = Column(String(100), nullable=False, unique=True)
    code = Column(String(50), nullable=False, unique=True)
    room_type = Column(String(50), nullable=False)
    capacity = Column(Integer, default=4)
    location = Column(String(200))
    equipment = Column(Text)
    description = Column(Text)
    is_available = Column(Boolean, default=True)

    reservations = relationship('MeetingReservation', back_populates='room')

    @property
    def room_type_info(self):
        return MEETING_ROOM_TYPES.get(self.room_type, {})

    @property
    def min_level_required(self):
        return self.room_type_info.get('min_level', 1)

    @property
    def room_name(self):
        return self.room_type_info.get('name', self.name)

    def can_reserve_by(self, user):
        return user.position_level >= self.min_level_required

    def __repr__(self):
        return f'<MeetingRoom {self.name} - {self.room_type}>'


class MeetingReservation(BaseModel):
    __tablename__ = 'meeting_reservations'

    reservation_no = Column(String(50), nullable=False, unique=True)
    room_id = Column(Integer, ForeignKey('meeting_rooms.id'), nullable=False)
    organizer_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    customer_id = Column(Integer, ForeignKey('customers.id'))
    title = Column(String(200), nullable=False)
    purpose = Column(String(500))
    attendee_count = Column(Integer, default=1)
    attendee_names = Column(Text)

    date = Column(Date, nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    actual_start_time = Column(Time)
    actual_end_time = Column(Time)

    status = Column(String(50), default='PENDING')
    check_in_code = Column(String(20), unique=True)
    check_in_time = Column(DateTime)
    check_out_time = Column(DateTime)
    remarks = Column(Text)

    approved_by_id = Column(Integer, ForeignKey('users.id'))
    approved_at = Column(DateTime)

    room = relationship('MeetingRoom', back_populates='reservations')
    organizer = relationship('User', back_populates='meeting_reservations')
    customer = relationship('Customer')
    approved_by = relationship('User', foreign_keys=[approved_by_id])

    @property
    def status_name(self):
        return MEETING_STATUSES.get(self.status, self.status)

    @property
    def duration_minutes(self):
        if self.actual_start_time and self.actual_end_time:
            start = self.actual_start_time
            end = self.actual_end_time
            return (end.hour * 60 + end.minute) - (start.hour * 60 + start.minute)
        return 0

    def can_check_in(self):
        return self.status in ['CONFIRMED']

    def can_cancel(self):
        return self.status in ['PENDING', 'CONFIRMED']

    def __repr__(self):
        return f'<MeetingReservation {self.reservation_no} - {self.title}>'
