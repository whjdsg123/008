#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CRM系统测试用例
"""

import unittest
import sys
import os
from datetime import date, time, timedelta
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils import init_db, get_session
from models import Base, User, SalesRegion, Lead, Customer, Contract, Budget, MeetingRoom
from services import (
    CustomerService, LeadService, FollowUpService, AfterSalesService,
    BudgetService, ExpenseService,
    ContractService,
    MeetingRoomService, MeetingReservationService,
    NotificationService, MessageService, TaskService,
)
from config import POSITION_LEVELS, MEETING_ROOM_TYPES


class TestCRMBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.temp_db = tempfile.mktemp(suffix='.db')
        cls.original_url = 'sqlite:///' + cls.temp_db

        from utils import database
        database.DATABASE_URL = cls.original_url
        database.engine = None
        database.SessionLocal = None
        database.engine, database.SessionLocal = None, None

        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from utils.database import Base

        cls.engine = create_engine(cls.original_url, echo=False)
        cls.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        Base.metadata.create_all(bind=cls.engine)

    def setUp(self):
        self.session = self.SessionLocal()
        self._create_test_data()

    def tearDown(self):
        self.session.rollback()
        self.session.close()

    @classmethod
    def tearDownClass(cls):
        import os
        if os.path.exists(cls.temp_db):
            os.remove(cls.temp_db)

    def _create_test_data(self):
        self.region = SalesRegion(name='测试区域', code='TEST', description='测试用销售区域')
        self.session.add(self.region)
        self.session.flush()

        self.system_user = User(
            username='system',
            password_hash='test',
            name='系统',
            position='SYSTEM',
            position_level=POSITION_LEVELS['VP'],
            is_director=True,
        )

        self.sales_staff = User(
            username='sales1',
            password_hash='test',
            name='销售代表',
            email='sales1@test.com',
            position='STAFF',
            position_level=POSITION_LEVELS['STAFF'],
            region_id=self.region.id,
            is_director=False,
        )

        self.sales_manager = User(
            username='manager1',
            password_hash='test',
            name='销售经理',
            email='manager1@test.com',
            position='MANAGER',
            position_level=POSITION_LEVELS['MANAGER'],
            region_id=self.region.id,
            is_director=False,
        )

        self.sales_director = User(
            username='director1',
            password_hash='test',
            name='销售总监',
            email='director1@test.com',
            position='DIRECTOR',
            position_level=POSITION_LEVELS['DIRECTOR'],
            region_id=self.region.id,
            is_director=True,
        )

        self.session.add_all([self.system_user, self.sales_staff, self.sales_manager, self.sales_director])

        self.budget = Budget(
            region_id=self.region.id,
            year=date.today().year,
            quarter=1,
            total_amount=Decimal('50000'),
            used_amount=Decimal('0'),
            frozen_amount=Decimal('0'),
            status='ALLOCATED',
        )
        self.session.add(self.budget)

        self.small_room = MeetingRoom(
            name='小型会议室',
            code='SMALL-TEST',
            room_type='SMALL_MEETING',
            capacity=6,
            is_available=True,
        )

        self.demo_room = MeetingRoom(
            name='演示室',
            code='DEMO-TEST',
            room_type='DEMO',
            capacity=20,
            is_available=True,
        )

        self.session.add_all([self.small_room, self.demo_room])
        self.session.commit()


class TestLeadService(TestCRMBase):
    def test_import_leads(self):
        service = LeadService(self.session)
        leads_data = [
            {
                'name': '测试公司A',
                'phone': '1234567890',
                'email': 'a@test.com',
                'company': '测试公司A',
                'source': '网络',
                'expected_amount': 10000,
            },
            {
                'name': '测试公司B',
                'phone': '0987654321',
                'email': 'b@test.com',
                'company': '测试公司B',
                'source': '展会',
                'expected_amount': 20000,
            },
        ]

        leads = service.import_leads(leads_data, sales_person_id=self.sales_staff.id)

        self.assertEqual(len(leads), 2)
        self.assertEqual(leads[0].name, '测试公司A')
        self.assertEqual(leads[0].status, 'NEW')
        self.assertEqual(leads[1].name, '测试公司B')

    def test_update_lead_status(self):
        service = LeadService(self.session)
        lead = Lead(name='测试线索', status='NEW')
        self.session.add(lead)
        self.session.commit()

        updated = service.update_lead_status(lead.id, 'CONTACTED')

        self.assertIsNotNone(updated)
        self.assertEqual(updated.status, 'CONTACTED')

    def test_convert_lead_to_customer(self):
        service = LeadService(self.session)
        lead = Lead(
            name='可转化客户',
            status='QUALIFIED',
            is_converted=False,
            sales_person_id=self.sales_staff.id,
        )
        self.session.add(lead)
        self.session.commit()

        customer = service.convert_to_customer(lead.id, {
            'birthday': date(1990, 1, 1),
            'is_vip': True,
        })

        self.assertIsNotNone(customer)
        self.assertEqual(customer.name, '可转化客户')
        self.assertTrue(customer.is_vip)

        self.session.refresh(lead)
        self.assertTrue(lead.is_converted)
        self.assertEqual(lead.converted_customer_id, customer.id)


class TestBudgetService(TestCRMBase):
    def test_get_current_budget(self):
        service = BudgetService(self.session)
        budget = service.get_current_budget(self.region.id)

        self.assertIsNotNone(budget)
        self.assertEqual(budget.total_amount, Decimal('50000'))

    def test_check_available_budget(self):
        service = BudgetService(self.session)

        self.assertTrue(service.check_available_budget(self.region.id, Decimal('10000')))
        self.assertFalse(service.check_available_budget(self.region.id, Decimal('60000')))

    def test_freeze_and_unfreeze_budget(self):
        service = BudgetService(self.session)

        result = service.freeze_budget(self.region.id, Decimal('5000'))
        self.assertTrue(result)

        self.session.refresh(self.budget)
        self.assertEqual(self.budget.frozen_amount, Decimal('5000'))
        self.assertEqual(self.budget.available_amount, Decimal('45000'))

        result2 = service.unfreeze_budget(self.region.id, Decimal('3000'))
        self.assertTrue(result2)

        self.session.refresh(self.budget)
        self.assertEqual(self.budget.frozen_amount, Decimal('2000'))


class TestExpenseService(TestCRMBase):
    def test_submit_expense_within_budget(self):
        service = ExpenseService(self.session)

        result = service.submit_expense({
            'submitter_id': self.sales_staff.id,
            'expense_type': '招待',
            'amount': 3000,
            'description': '客户招待',
            'expense_date': date.today(),
        })

        self.assertTrue(result['success'])
        self.assertIn('报告号', result['message'] or '已提交')

        self.session.refresh(self.budget)
        self.assertEqual(self.budget.frozen_amount, Decimal('3000'))

    def test_submit_expense_over_budget(self):
        service = ExpenseService(self.session)

        result = service.submit_expense({
            'submitter_id': self.sales_staff.id,
            'expense_type': '推广',
            'amount': 60000,
            'description': '市场推广',
            'expense_date': date.today(),
        })

        self.assertFalse(result['success'])
        self.assertIn('预算不足', result['message'])

    def test_approve_expense(self):
        expense_service = ExpenseService(self.session)

        submit_result = expense_service.submit_expense({
            'submitter_id': self.sales_staff.id,
            'expense_type': '交通',
            'amount': 1000,
            'description': '出差交通',
            'expense_date': date.today(),
        })

        self.assertTrue(submit_result['success'])

        approve_result = expense_service.approve_expense(
            expense_id=submit_result['expense_id'],
            reviewer_id=self.sales_director.id,
            approved=True,
            comments='同意',
        )

        self.assertTrue(approve_result['success'])
        self.assertEqual(approve_result['new_status'], '已通过')

        self.session.refresh(self.budget)
        self.assertEqual(self.budget.used_amount, Decimal('1000'))
        self.assertEqual(self.budget.frozen_amount, Decimal('0'))


class TestContractService(TestCRMBase):
    def test_create_contract(self):
        service = ContractService(self.session)
        customer = Customer(
            name='合同客户',
            sales_person_id=self.sales_staff.id,
        )
        self.session.add(customer)
        self.session.commit()

        contract = service.create_contract({
            'customer_id': customer.id,
            'sales_person_id': self.sales_staff.id,
            'title': '测试合同',
            'amount': 50000,
            'start_date': date.today(),
            'end_date': date.today() + timedelta(days=365),
        })

        self.assertIsNotNone(contract)
        self.assertEqual(contract.title, '测试合同')
        self.assertEqual(contract.status, 'DRAFT')

    def test_submit_and_approve_contract(self):
        contract_service = ContractService(self.session)
        customer = Customer(
            name='审批客户',
            sales_person_id=self.sales_staff.id,
        )
        self.session.add(customer)
        self.session.commit()

        contract = contract_service.create_contract({
            'customer_id': customer.id,
            'sales_person_id': self.sales_staff.id,
            'title': '待审批合同',
            'amount': 100000,
            'start_date': date.today(),
            'end_date': date.today() + timedelta(days=365),
        })

        submit_result = contract_service.submit_contract(contract.id)
        self.assertTrue(submit_result['success'])

        self.session.refresh(contract)
        review_result = contract_service.review_contract(
            contract_id=contract.id,
            reviewer_id=self.sales_director.id,
            approved=True,
            comments='同意',
        )

        self.assertTrue(review_result['success'])

        self.session.refresh(contract)
        sign_result = contract_service.sign_contract(contract.id)
        self.assertTrue(sign_result['success'])

        self.session.refresh(customer)
        self.assertEqual(customer.total_amount, Decimal('100000'))
        self.assertEqual(customer.total_orders, 1)
        self.assertEqual(customer.status, 'SIGNED')


class TestMeetingService(TestCRMBase):
    def test_room_access_by_position(self):
        service = MeetingRoomService(self.session)

        staff_rooms = service.get_available_rooms(self.sales_staff)
        self.assertEqual(len(staff_rooms), 1)
        self.assertEqual(staff_rooms[0].room_type, 'SMALL_MEETING')

        manager_rooms = service.get_available_rooms(self.sales_manager)
        self.assertEqual(len(manager_rooms), 2)

    def test_reserve_room_success(self):
        service = MeetingReservationService(self.session)

        result = service.reserve_room({
            'room_id': self.small_room.id,
            'organizer_id': self.sales_staff.id,
            'title': '测试预约',
            'date': date.today() + timedelta(days=1),
            'start_time': time(10, 0),
            'end_time': time(11, 0),
        })

        self.assertTrue(result['success'])
        self.assertIsNotNone(result['check_in_code'])

    def test_reserve_room_insufficient_level(self):
        service = MeetingReservationService(self.session)

        result = service.reserve_room({
            'room_id': self.demo_room.id,
            'organizer_id': self.sales_staff.id,
            'title': '测试预约',
            'date': date.today() + timedelta(days=1),
            'start_time': time(10, 0),
            'end_time': time(11, 0),
        })

        self.assertFalse(result['success'])
        self.assertIn('职级不足', result['message'])

    def test_check_in_and_out(self):
        service = MeetingReservationService(self.session)

        reserve_result = service.reserve_room({
            'room_id': self.small_room.id,
            'organizer_id': self.sales_staff.id,
            'title': '签到测试',
            'date': date.today(),
            'start_time': time(10, 0),
            'end_time': time(11, 0),
        })

        self.assertTrue(reserve_result['success'])

        check_in_result = service.check_in(
            reserve_result['reservation_id'],
            reserve_result['check_in_code'],
        )
        self.assertTrue(check_in_result['success'])

        check_out_result = service.check_out(reserve_result['reservation_id'])
        self.assertTrue(check_out_result['success'])
        self.assertGreaterEqual(check_out_result['duration_minutes'], 0)


class TestMessageService(TestCRMBase):
    def test_send_and_read_message(self):
        service = MessageService(self.session)

        message = service.send_system_message(
            receiver_id=self.sales_staff.id,
            title='测试消息',
            content='这是一条测试消息',
        )

        self.assertIsNotNone(message)

        unread = service.get_unread_messages(self.sales_staff.id)
        self.assertEqual(len(unread), 1)
        self.assertEqual(service.get_unread_count(self.sales_staff.id), 1)

        service.mark_as_read(message.id, self.sales_staff.id)
        self.assertEqual(service.get_unread_count(self.sales_staff.id), 0)


class TestTaskService(TestCRMBase):
    def test_create_and_complete_task(self):
        service = TaskService(self.session)

        task = service.create_task({
            'assignee_id': self.sales_staff.id,
            'title': '测试任务',
            'description': '这是一个测试任务',
            'due_date': date.today() + timedelta(days=3),
            'priority': 'HIGH',
        })

        self.assertIsNotNone(task)
        self.assertEqual(task.status, 'PENDING')

        tasks = service.get_tasks_by_assignee(self.sales_staff.id)
        self.assertEqual(len(tasks), 1)

        completed = service.complete_task(task.id)
        self.assertIsNotNone(completed)
        self.assertEqual(completed.status, 'COMPLETED')
        self.assertIsNotNone(completed.completed_at)

    def test_task_statistics(self):
        service = TaskService(self.session)

        service.create_task({
            'assignee_id': self.sales_staff.id,
            'title': '任务1',
            'due_date': date.today() + timedelta(days=1),
        })

        task2 = service.create_task({
            'assignee_id': self.sales_staff.id,
            'title': '任务2',
            'due_date': date.today() + timedelta(days=2),
        })

        service.complete_task(task2.id)

        stats = service.get_task_statistics(self.sales_staff.id)

        self.assertEqual(stats['total_tasks'], 2)
        self.assertEqual(stats['pending'], 1)
        self.assertEqual(stats['completed'], 1)
        self.assertEqual(stats['completion_rate'], 50.0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
