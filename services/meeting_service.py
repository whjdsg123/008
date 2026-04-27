from datetime import date, datetime, time, timedelta
from typing import List, Optional, Dict, Any
import uuid
import random
import string

from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from models import MeetingRoom, MeetingReservation, User, Customer
from config import MEETING_STATUSES, MEETING_ROOM_TYPES, POSITION_LEVELS
from utils import QRCodeGenerator


class MeetingRoomService:
    def __init__(self, session: Session):
        self.session = session

    def create_room(self, room_data: Dict[str, Any]) -> MeetingRoom:
        room = MeetingRoom(
            name=room_data.get('name'),
            code=room_data.get('code'),
            room_type=room_data.get('room_type'),
            capacity=room_data.get('capacity', 4),
            location=room_data.get('location'),
            equipment=room_data.get('equipment'),
            description=room_data.get('description'),
            is_available=room_data.get('is_available', True),
        )
        self.session.add(room)
        self.session.commit()
        return room

    def get_available_rooms(self, user: User = None) -> List[MeetingRoom]:
        query = self.session.query(MeetingRoom).filter(MeetingRoom.is_available == True)

        if user:
            user_level = user.position_level
            accessible_room_types = [
                rt for rt, info in MEETING_ROOM_TYPES.items()
                if user_level >= info.get('min_level', 1)
            ]
            query = query.filter(MeetingRoom.room_type.in_(accessible_room_types))

        return query.all()

    def get_room_by_id(self, room_id: int) -> Optional[MeetingRoom]:
        return self.session.query(MeetingRoom).filter(MeetingRoom.id == room_id).first()

    def get_room_by_code(self, code: str) -> Optional[MeetingRoom]:
        return self.session.query(MeetingRoom).filter(MeetingRoom.code == code).first()

    def check_room_availability(self, room_id: int, check_date: date,
                                  start_time: time, end_time: time) -> bool:
        reservations = self.session.query(MeetingReservation).filter(
            MeetingReservation.room_id == room_id,
            MeetingReservation.date == check_date,
            MeetingReservation.status.not_in(['CANCELLED', 'COMPLETED']),
        ).all()

        for resv in reservations:
            if self._time_overlap(start_time, end_time, resv.start_time, resv.end_time):
                return False

        return True

    def _time_overlap(self, s1: time, e1: time, s2: time, e2: time) -> bool:
        return not (e1 <= s2 or s1 >= e2)

    def get_room_schedule(self, room_id: int, schedule_date: date) -> List[MeetingReservation]:
        return self.session.query(MeetingReservation).filter(
            MeetingReservation.room_id == room_id,
            MeetingReservation.date == schedule_date,
            MeetingReservation.status.not_in(['CANCELLED']),
        ).order_by(MeetingReservation.start_time).all()


class MeetingReservationService:
    def __init__(self, session: Session):
        self.session = session

    def _generate_reservation_no(self) -> str:
        today = date.today()
        date_str = today.strftime('%Y%m%d')
        uuid_str = str(uuid.uuid4())[:6].upper()
        return f'MR-{date_str}-{uuid_str}'

    def _generate_check_in_code(self) -> str:
        return ''.join(random.choices(string.digits, k=6))

    def reserve_room(self, reservation_data: Dict[str, Any]) -> Dict[str, Any]:
        room_id = reservation_data.get('room_id')
        organizer_id = reservation_data.get('organizer_id')
        resv_date = reservation_data.get('date', date.today())
        start_time = reservation_data.get('start_time')
        end_time = reservation_data.get('end_time')

        room = self.session.query(MeetingRoom).filter(MeetingRoom.id == room_id).first()
        if not room:
            return {'success': False, 'message': '会议室不存在'}

        if not room.is_available:
            return {'success': False, 'message': '会议室当前不可用'}

        organizer = self.session.query(User).filter(User.id == organizer_id).first()
        if not organizer:
            return {'success': False, 'message': '预约人不存在'}

        if not room.can_reserve_by(organizer):
            required_level = room.min_level_required
            user_level = organizer.position_level
            return {
                'success': False,
                'message': f'职级不足，无法预约此会议室。'
                          f'要求职级级别: {required_level}, 当前职级级别: {user_level}',
                'required_level': required_level,
                'user_level': user_level,
            }

        room_service = MeetingRoomService(self.session)
        if not room_service.check_room_availability(room_id, resv_date, start_time, end_time):
            return {'success': False, 'message': '该时间段会议室已被占用'}

        check_in_code = self._generate_check_in_code()
        while self.session.query(MeetingReservation).filter(
            MeetingReservation.check_in_code == check_in_code
        ).first():
            check_in_code = self._generate_check_in_code()

        reservation = MeetingReservation(
            reservation_no=self._generate_reservation_no(),
            room_id=room_id,
            organizer_id=organizer_id,
            customer_id=reservation_data.get('customer_id'),
            title=reservation_data.get('title'),
            purpose=reservation_data.get('purpose'),
            attendee_count=reservation_data.get('attendee_count', 1),
            attendee_names=reservation_data.get('attendee_names'),
            date=resv_date,
            start_time=start_time,
            end_time=end_time,
            status='CONFIRMED',
            check_in_code=check_in_code,
            remarks=reservation_data.get('remarks'),
        )
        self.session.add(reservation)
        self.session.commit()

        check_in_url = QRCodeGenerator.generate_check_in_url(reservation.id, check_in_code)

        return {
            'success': True,
            'message': '会议室预约成功',
            'reservation_id': reservation.id,
            'reservation_no': reservation.reservation_no,
            'room_name': room.name,
            'check_in_code': check_in_code,
            'check_in_url': check_in_url,
        }

    def check_in(self, reservation_id: int, check_in_code: str) -> Dict[str, Any]:
        reservation = self.session.query(MeetingReservation).filter(
            MeetingReservation.id == reservation_id
        ).first()

        if not reservation:
            return {'success': False, 'message': '预约不存在'}

        if reservation.check_in_code != check_in_code:
            return {'success': False, 'message': '签到码错误'}

        if reservation.status != 'CONFIRMED':
            return {'success': False, 'message': f'当前状态{reservation.status_name}无法签到'}

        now = datetime.now()
        reservation.status = 'CHECKED_IN'
        reservation.check_in_time = now
        reservation.actual_start_time = now.time()

        self.session.commit()

        return {
            'success': True,
            'message': '签到成功',
            'reservation_id': reservation.id,
            'check_in_time': reservation.check_in_time.isoformat(),
        }

    def check_out(self, reservation_id: int) -> Dict[str, Any]:
        reservation = self.session.query(MeetingReservation).filter(
            MeetingReservation.id == reservation_id
        ).first()

        if not reservation:
            return {'success': False, 'message': '预约不存在'}

        if reservation.status != 'CHECKED_IN':
            return {'success': False, 'message': f'当前状态{reservation.status_name}无法签退'}

        now = datetime.now()
        reservation.status = 'COMPLETED'
        reservation.check_out_time = now
        reservation.actual_end_time = now.time()

        self.session.commit()

        duration = reservation.duration_minutes

        return {
            'success': True,
            'message': '签退成功',
            'reservation_id': reservation.id,
            'check_out_time': reservation.check_out_time.isoformat(),
            'duration_minutes': duration,
            'duration_hours': round(duration / 60, 2),
        }

    def cancel_reservation(self, reservation_id: int, user_id: int = None) -> Dict[str, Any]:
        reservation = self.session.query(MeetingReservation).filter(
            MeetingReservation.id == reservation_id
        ).first()

        if not reservation:
            return {'success': False, 'message': '预约不存在'}

        if not reservation.can_cancel():
            return {'success': False, 'message': f'当前状态{reservation.status_name}无法取消'}

        if user_id and reservation.organizer_id != user_id:
            user = self.session.query(User).filter(User.id == user_id).first()
            if not user or not user.is_director:
                return {'success': False, 'message': '只有预约人或销售总监可以取消预约'}

        reservation.status = 'CANCELLED'
        self.session.commit()

        return {
            'success': True,
            'message': '预约已取消',
            'reservation_id': reservation.id,
        }

    def get_reservation_by_id(self, reservation_id: int) -> Optional[MeetingReservation]:
        return self.session.query(MeetingReservation).filter(
            MeetingReservation.id == reservation_id
        ).first()

    def get_reservations_by_organizer(self, organizer_id: int) -> List[MeetingReservation]:
        return self.session.query(MeetingReservation).filter(
            MeetingReservation.organizer_id == organizer_id
        ).order_by(MeetingReservation.date.desc(), MeetingReservation.start_time.desc()).all()

    def get_reservations_by_room(self, room_id: int, start_date: date = None) -> List[MeetingReservation]:
        query = self.session.query(MeetingReservation).filter(
            MeetingReservation.room_id == room_id
        )
        if start_date:
            query = query.filter(MeetingReservation.date >= start_date)

        return query.order_by(MeetingReservation.date, MeetingReservation.start_time).all()

    def get_today_reservations(self) -> List[MeetingReservation]:
        return self.session.query(MeetingReservation).filter(
            MeetingReservation.date == date.today(),
            MeetingReservation.status.not_in(['CANCELLED']),
        ).order_by(MeetingReservation.start_time).all()

    def get_pending_check_in(self) -> List[MeetingReservation]:
        now = datetime.now()
        today = date.today()
        current_time = now.time()

        return self.session.query(MeetingReservation).filter(
            MeetingReservation.date == today,
            MeetingReservation.status == 'CONFIRMED',
            MeetingReservation.start_time <= current_time,
        ).order_by(MeetingReservation.start_time).all()

    def get_reservation_qr_code(self, reservation_id: int, output_path: str = None) -> Dict[str, Any]:
        reservation = self.get_reservation_by_id(reservation_id)
        if not reservation:
            return {'success': False, 'message': '预约不存在'}

        check_in_url = QRCodeGenerator.generate_check_in_url(reservation.id, reservation.check_in_code)

        if output_path:
            QRCodeGenerator.generate_qr_image_path(
                reservation.id, reservation.room_id, reservation.check_in_code, output_path
            )
            return {
                'success': True,
                'check_in_url': check_in_url,
                'check_in_code': reservation.check_in_code,
                'qr_image_path': output_path,
            }

        qr_data = QRCodeGenerator.generate_meeting_qr(
            reservation.id, reservation.room_id, reservation.check_in_code
        )
        return {
            'success': True,
            'check_in_url': check_in_url,
            'check_in_code': reservation.check_in_code,
            'qr_data': qr_data,
        }

    def get_usage_statistics(self, start_date: date = None, end_date: date = None) -> Dict[str, Any]:
        query = self.session.query(MeetingReservation).filter(
            MeetingReservation.status == 'COMPLETED'
        )

        if start_date:
            query = query.filter(MeetingReservation.date >= start_date)
        if end_date:
            query = query.filter(MeetingReservation.date <= end_date)

        reservations = query.all()

        total_duration = sum(r.duration_minutes for r in reservations)

        room_usage = {}
        for r in reservations:
            room_name = r.room.name if r.room else '未知'
            if room_name not in room_usage:
                room_usage[room_name] = {'count': 0, 'total_minutes': 0}
            room_usage[room_name]['count'] += 1
            room_usage[room_name]['total_minutes'] += r.duration_minutes

        return {
            'total_reservations': len(reservations),
            'total_duration_minutes': total_duration,
            'total_duration_hours': round(total_duration / 60, 2),
            'average_duration_minutes': round(total_duration / len(reservations), 1) if reservations else 0,
            'room_usage': room_usage,
        }
