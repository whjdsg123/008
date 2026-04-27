#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
客户关系管理系统 (CRM System)
支持客户全流程管理、销售预算管控、合同审核、会议室预约、消息通知
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from utils import init_db, get_session
from models import User, SalesRegion, Lead, Customer, Contract, Budget, ExpenseReport, MeetingRoom
from services import (
    CustomerService, LeadService, FollowUpService, AfterSalesService,
    BudgetService, ExpenseService,
    ContractService,
    MeetingRoomService, MeetingReservationService,
    NotificationService, MessageService, TaskService,
)
from config import POSITION_LEVELS, MEETING_ROOM_TYPES


def initialize_database():
    print("初始化数据库...")
    init_db()
    print("数据库初始化完成")


def create_sample_data(session):
    print("\n创建示例数据...")

    region1 = SalesRegion(name='华东区', code='EAST', description='上海、江苏、浙江、安徽')
    region2 = SalesRegion(name='华南区', code='SOUTH', description='广东、福建、海南')
    region3 = SalesRegion(name='华北区', code='NORTH', description='北京、天津、河北、山东')
    session.add_all([region1, region2, region3])
    session.flush()

    system_user = User(
        username='system',
        password_hash='system_hash',
        name='系统管理员',
        email='system@example.com',
        position='SYSTEM',
        position_level=POSITION_LEVELS['VP'],
        is_active=True,
        is_director=True,
    )

    user1 = User(
        username='zhangsan',
        password_hash='hash_123',
        name='张三',
        email='zhangsan@example.com',
        phone='13800138001',
        position='SALES_MANAGER',
        position_level=POSITION_LEVELS['MANAGER'],
        region_id=region1.id,
        is_active=True,
        is_director=False,
    )

    user2 = User(
        username='lisi',
        password_hash='hash_456',
        name='李四',
        email='lisi@example.com',
        phone='13800138002',
        position='SENIOR_STAFF',
        position_level=POSITION_LEVELS['SENIOR_STAFF'],
        region_id=region1.id,
        is_active=True,
        is_director=False,
    )

    user3 = User(
        username='wangwu',
        password_hash='hash_789',
        name='王五',
        email='wangwu@example.com',
        phone='13800138003',
        position='SALES_DIRECTOR',
        position_level=POSITION_LEVELS['DIRECTOR'],
        region_id=region1.id,
        is_active=True,
        is_director=True,
    )

    session.add_all([system_user, user1, user2, user3])
    session.flush()

    budget1 = Budget(
        region_id=region1.id,
        year=date.today().year,
        quarter=1,
        total_amount=Decimal('100000'),
        used_amount=Decimal('0'),
        frozen_amount=Decimal('0'),
        status='ALLOCATED',
        remarks='华东区第一季度营销预算',
    )
    session.add(budget1)

    room1 = MeetingRoom(
        name='小型接待室A',
        code='SMALL-A',
        room_type='SMALL_MEETING',
        capacity=6,
        location='3楼东侧',
        equipment='投影仪、白板、视频会议系统',
        description='适合小型客户接待',
        is_available=True,
    )

    room2 = MeetingRoom(
        name='客户接待室B',
        code='MEETING-B',
        room_type='MEETING',
        capacity=12,
        location='2楼中区',
        equipment='大型投影仪、视频会议系统、音响设备',
        description='中型客户接待洽谈',
        is_available=True,
    )

    room3 = MeetingRoom(
        name='产品演示室',
        code='DEMO-1',
        room_type='DEMO',
        capacity=20,
        location='1楼西侧',
        equipment='专业演示设备、大屏幕、音响系统、产品展示区',
        description='产品演示和客户培训',
        is_available=True,
    )

    room4 = MeetingRoom(
        name='VIP演示室',
        code='VIP-DEMO',
        room_type='VIP_DEMO',
        capacity=30,
        location='18楼',
        equipment='顶级演示设备、贵宾休息区、茶水服务',
        description='重要客户VIP接待',
        is_available=True,
    )

    session.add_all([room1, room2, room3, room4])
    session.commit()

    print("示例数据创建完成")
    return {
        'regions': [region1, region2, region3],
        'users': [system_user, user1, user2, user3],
        'budgets': [budget1],
        'rooms': [room1, room2, room3, room4],
    }


def demonstrate_customer_flow(session, sample_data):
    print("\n" + "=" * 60)
    print("一、客户全流程管理演示")
    print("=" * 60)

    users = sample_data['users']
    zhangsan = users[1]
    lisi = users[2]

    lead_service = LeadService(session)
    customer_service = CustomerService(session)
    follow_up_service = FollowUpService(session)

    print("\n1. 导入线索...")
    leads_data = [
        {
            'name': '阿里巴巴集团',
            'phone': '0571-88888888',
            'email': 'contact@alibaba.com',
            'company': '阿里巴巴集团',
            'position': '采购总监',
            'source': '网络推广',
            'expected_amount': 500000,
        },
        {
            'name': '腾讯科技',
            'phone': '0755-66666666',
            'email': 'contact@tencent.com',
            'company': '腾讯科技有限公司',
            'position': '技术经理',
            'source': '展会活动',
            'expected_amount': 800000,
        },
    ]

    leads = lead_service.import_leads(leads_data, sales_person_id=zhangsan.id)
    print(f"   成功导入 {len(leads)} 条线索")
    for lead in leads:
        print(f"   - {lead.name} (状态: {lead.status_name})")

    print("\n2. 跟进线索...")
    for lead in leads:
        lead_service.update_lead_status(lead.id, 'CONTACTED')
        print(f"   {lead.name}: 状态更新为 {lead.status_name}")

        follow_up_service.add_follow_up({
            'lead_id': lead.id,
            'sales_person_id': zhangsan.id,
            'contact_way': '电话',
            'content': f'首次电话联系{lead.name}，对方表示有初步兴趣，约定下周面谈。',
            'result': '有初步意向',
            'next_follow_date': date.today() + timedelta(days=3),
        })
        print(f"   {lead.name}: 已添加跟进记录")

    print("\n3. 线索转化为客户...")
    lead_alibaba = leads[0]
    lead_service.update_lead_status(lead_alibaba.id, 'QUALIFIED')

    customer = lead_service.convert_to_customer(lead_alibaba.id, {
        'birthday': date(1980, 5, 15),
        'credit_rating': 'A',
        'is_vip': True,
    })

    if customer:
        print(f"   线索 {lead_alibaba.name} 已成功转化为客户")
        print(f"   客户信息: {customer.name}, VIP: {customer.is_vip}, 信用等级: {customer.credit_rating}")

        customer_service.update_customer_status(customer.id, 'INTENTION')
        print(f"   客户状态更新为: {customer.status_name}")
    else:
        print("   线索转化失败")

    print("\n4. 创建售后服务记录...")
    after_sales_service = AfterSalesService(session)
    service = after_sales_service.create_service({
        'customer_id': customer.id if customer else None,
        'service_type': '产品安装',
        'service_content': '上门安装企业管理系统并进行使用培训',
        'service_person': '技术支持-赵工',
        'result': '安装完成，客户满意',
        'satisfaction': 5,
    })
    print(f"   售后服务记录已创建: {service.service_type}, 满意度: {service.satisfaction}星")


def demonstrate_budget_control(session, sample_data):
    print("\n" + "=" * 60)
    print("二、销售预算与费用管控演示")
    print("=" * 60)

    users = sample_data['users']
    zhangsan = users[1]
    wangwu = users[3]

    budget_service = BudgetService(session)
    expense_service = ExpenseService(session)

    print("\n1. 查看当前预算情况...")
    region = sample_data['regions'][0]
    budget = budget_service.get_current_budget(region.id)
    if budget:
        print(f"   区域: {budget.region.name}")
        print(f"   总预算: ¥{budget.total_amount:,.2f}")
        print(f"   已使用: ¥{budget.used_amount:,.2f}")
        print(f"   已冻结: ¥{budget.frozen_amount:,.2f}")
        print(f"   可用预算: ¥{budget.available_amount:,.2f}")

    print("\n2. 提交正常金额报销申请...")
    result = expense_service.submit_expense({
        'submitter_id': zhangsan.id,
        'expense_type': '客户招待',
        'amount': 5000,
        'description': '招待阿里巴巴集团客户，商务宴请',
        'expense_date': date.today(),
    })
    print(f"   结果: {result['message']}")
    if result['success']:
        print(f"   报销单号: {result['report_no']}")

    print("\n3. 查看预算冻结情况...")
    session.refresh(budget)
    print(f"   总预算: ¥{budget.total_amount:,.2f}")
    print(f"   已冻结: ¥{budget.frozen_amount:,.2f}")
    print(f"   可用预算: ¥{budget.available_amount:,.2f}")

    print("\n4. 尝试提交超预算报销申请...")
    result2 = expense_service.submit_expense({
        'submitter_id': zhangsan.id,
        'expense_type': '市场推广',
        'amount': 200000,
        'description': '大型展会展位费用',
        'expense_date': date.today(),
    })
    print(f"   结果: {result2['message']}")
    if not result2['success']:
        print(f"   可用: ¥{result2.get('available', 0):,.2f}, 申请: ¥{result2.get('requested', 0):,.2f}")

    print("\n5. 销售总监审批报销...")
    if result['success']:
        expense_id = result['expense_id']
        approve_result = expense_service.approve_expense(
            expense_id=expense_id,
            reviewer_id=wangwu.id,
            approved=True,
            comments='符合公司政策，同意报销',
        )
        print(f"   审批结果: {approve_result['message']}")
        print(f"   新状态: {approve_result['new_status']}")

    print("\n6. 查看预算扣减情况...")
    session.refresh(budget)
    print(f"   总预算: ¥{budget.total_amount:,.2f}")
    print(f"   已使用: ¥{budget.used_amount:,.2f}")
    print(f"   已冻结: ¥{budget.frozen_amount:,.2f}")
    print(f"   可用预算: ¥{budget.available_amount:,.2f}")


def demonstrate_contract_approval(session, sample_data):
    print("\n" + "=" * 60)
    print("三、销售成果认领与审核演示")
    print("=" * 60)

    users = sample_data['users']
    zhangsan = users[1]
    wangwu = users[3]

    contract_service = ContractService(session)
    customer_service = CustomerService(session)

    print("\n1. 创建合同草稿...")
    customers = customer_service.get_customers_by_sales_person(zhangsan.id)
    if customers:
        customer = customers[0]
        contract = contract_service.create_contract({
            'customer_id': customer.id,
            'sales_person_id': zhangsan.id,
            'title': '企业管理系统采购合同',
            'amount': 300000,
            'start_date': date.today(),
            'end_date': date.today() + timedelta(days=365),
            'payment_method': '分期付款: 30%预付, 60%验收, 10%质保',
            'product_description': '客户关系管理系统(CRM)企业版',
        })
        print(f"   合同创建成功: {contract.contract_no}")
        print(f"   合同标题: {contract.title}")
        print(f"   合同金额: ¥{contract.amount:,.2f}")
        print(f"   当前状态: {contract.status_name}")

        print("\n2. 销售提交合同...")
        submit_result = contract_service.submit_contract(contract.id)
        print(f"   结果: {submit_result['message']}")
        if submit_result['success']:
            print(f"   是否查重发现重复: {submit_result['is_duplicate']}")
            print(f"   下一步: {submit_result['next_step']}")

        print("\n3. 销售总监审核合同...")
        if submit_result['success']:
            review_result = contract_service.review_contract(
                contract_id=contract.id,
                reviewer_id=wangwu.id,
                approved=True,
                comments='合同内容完整，符合公司标准条款，同意通过',
            )
            print(f"   审核结果: {review_result['message']}")
            if review_result['success']:
                print(f"   新状态: {review_result['new_status']}")

        print("\n4. 签署合同...")
        session.refresh(contract)
        if contract.status == 'APPROVED':
            sign_result = contract_service.sign_contract(contract.id)
            print(f"   签署结果: {sign_result['message']}")
            if sign_result['success']:
                print(f"   签署时间: {sign_result['signed_at']}")

            print("\n5. 查看客户累计金额更新...")
            session.refresh(customer)
            print(f"   客户名称: {customer.name}")
            print(f"   累计订单数: {customer.total_orders}")
            print(f"   累计金额: ¥{customer.total_amount:,.2f}")
            print(f"   客户状态: {customer.status_name}")


def demonstrate_meeting_booking(session, sample_data):
    print("\n" + "=" * 60)
    print("四、会议室与演示室预约演示")
    print("=" * 60)

    users = sample_data['users']
    zhangsan = users[1]
    lisi = users[2]

    room_service = MeetingRoomService(session)
    reservation_service = MeetingReservationService(session)

    print("\n1. 查看不同职级可预约的会议室...")
    print(f"\n   张三 (职级级别: {zhangsan.position_level}) 可预约:")
    zhangsan_rooms = room_service.get_available_rooms(zhangsan)
    for room in zhangsan_rooms:
        print(f"   - {room.name} ({room.room_name}, 容量: {room.capacity}人)")

    print(f"\n   李四 (职级级别: {lisi.position_level}) 可预约:")
    lisi_rooms = room_service.get_available_rooms(lisi)
    for room in lisi_rooms:
        print(f"   - {room.name} ({room.room_name}, 容量: {room.capacity}人)")

    print("\n2. 张三预约VIP演示室 (职级不足，应该失败)...")
    vip_room = room_service.get_room_by_code('VIP-DEMO')
    if vip_room:
        result = reservation_service.reserve_room({
            'room_id': vip_room.id,
            'organizer_id': zhangsan.id,
            'title': '重要客户产品演示',
            'purpose': '向VIP客户展示公司核心产品',
            'attendee_count': 15,
            'date': date.today() + timedelta(days=1),
            'start_time': time(14, 0),
            'end_time': time(16, 0),
        })
        print(f"   结果: {result['message']}")

    print("\n3. 张三预约产品演示室 (职级足够，应该成功)...")
    demo_room = room_service.get_room_by_code('DEMO-1')
    if demo_room:
        result2 = reservation_service.reserve_room({
            'room_id': demo_room.id,
            'organizer_id': zhangsan.id,
            'title': '阿里巴巴客户产品演示',
            'purpose': '向阿里巴巴集团客户展示CRM系统功能',
            'attendee_count': 8,
            'date': date.today() + timedelta(days=1),
            'start_time': time(10, 0),
            'end_time': time(12, 0),
        })
        print(f"   结果: {result2['message']}")
        if result2['success']:
            print(f"   预约单号: {result2['reservation_no']}")
            print(f"   签到码: {result2['check_in_code']}")
            print(f"   签到URL: {result2['check_in_url']}")

    print("\n4. 李四预约同一时间段同一会议室 (时间冲突，应该失败)...")
    if demo_room and result2['success']:
        result3 = reservation_service.reserve_room({
            'room_id': demo_room.id,
            'organizer_id': lisi.id,
            'title': '腾讯客户洽谈',
            'purpose': '腾讯科技客户商务洽谈',
            'attendee_count': 4,
            'date': date.today() + timedelta(days=1),
            'start_time': time(11, 0),
            'end_time': time(13, 0),
        })
        print(f"   结果: {result3['message']}")

    print("\n5. 模拟扫码签到...")
    if result2['success']:
        reservation_id = result2['reservation_id']
        check_in_code = result2['check_in_code']

        check_in_result = reservation_service.check_in(reservation_id, check_in_code)
        print(f"   签到结果: {check_in_result['message']}")
        if check_in_result['success']:
            print(f"   签到时间: {check_in_result['check_in_time']}")

    print("\n6. 模拟签退，记录使用时长...")
    if result2['success'] and check_in_result['success']:
        check_out_result = reservation_service.check_out(reservation_id)
        print(f"   签退结果: {check_out_result['message']}")
        if check_out_result['success']:
            print(f"   签退时间: {check_out_result['check_out_time']}")
            print(f"   使用时长: {check_out_result['duration_minutes']} 分钟 ({check_out_result['duration_hours']} 小时)")


def demonstrate_notification_system(session, sample_data):
    print("\n" + "=" * 60)
    print("五、消息通知与待办提醒演示")
    print("=" * 60)

    users = sample_data['users']
    zhangsan = users[1]

    message_service = MessageService(session)
    notification_service = NotificationService(session)
    task_service = TaskService(session)
    customer_service = CustomerService(session)

    print("\n1. 发送系统消息...")
    message = message_service.send_system_message(
        receiver_id=zhangsan.id,
        title='系统维护通知',
        content='系统将于今晚22:00-24:00进行维护，请提前保存好您的工作。',
    )
    print(f"   消息ID: {message.id}")
    print(f"   消息标题: {message.title}")

    print("\n2. 查看未读消息...")
    unread = message_service.get_unread_messages(zhangsan.id)
    print(f"   未读消息数: {len(unread)}")
    for msg in unread:
        print(f"   - {msg.title} (发送时间: {msg.created_at})")

    print(f"\n   未读计数: {message_service.get_unread_count(zhangsan.id)}")

    print("\n3. 标记消息为已读...")
    if unread:
        message_service.mark_as_read(unread[0].id, zhangsan.id)
        print(f"   已标记消息为已读")
        print(f"   剩余未读计数: {message_service.get_unread_count(zhangsan.id)}")

    print("\n4. 创建回访任务...")
    customers = customer_service.get_customers_by_sales_person(zhangsan.id)
    if customers:
        customer = customers[0]
        task = task_service.create_follow_up_task(
            customer_id=customer.id,
            assignee_id=zhangsan.id,
            due_date=date.today() + timedelta(days=2),
            title=f'回访任务: {customer.name}',
            description=f'请在{date.today() + timedelta(days=2)}前完成对{customer.name}的回访，'
                       f'了解合同执行情况和客户满意度。',
        )
        print(f"   任务创建成功: {task.title}")
        print(f"   截止日期: {task.due_date}")
        print(f"   优先级: {task.priority}")

    print("\n5. 查看待办任务...")
    tasks = task_service.get_tasks_by_assignee(zhangsan.id)
    print(f"   待办任务数: {len(tasks)}")
    for task in tasks:
        print(f"   - {task.title} (截止: {task.due_date}, 状态: {task.status_name})")

    print("\n6. 完成任务...")
    if tasks:
        completed_task = task_service.complete_task(tasks[0].id)
        if completed_task:
            print(f"   任务已完成: {completed_task.title}")
            print(f"   完成时间: {completed_task.completed_at}")

    print("\n7. 检查今日生日客户并发送祝福...")
    birthday_result = notification_service.check_and_send_birthday_notifications()
    print(f"   今日生日客户数: {birthday_result['total_customers']}")
    print(f"   邮件发送成功: {birthday_result['sent_count']}")
    print(f"   邮件发送失败: {birthday_result['failed_count']}")

    print("\n8. 检查即将到期的合同...")
    expiry_result = notification_service.check_and_send_contract_expiry_notifications(days_before=30)
    print(f"   30天内到期合同数: {expiry_result['total_contracts']}")
    print(f"   邮件发送成功: {expiry_result['sent_count']}")

    print("\n9. 任务统计...")
    stats = task_service.get_task_statistics(zhangsan.id)
    print(f"   总任务数: {stats['total_tasks']}")
    print(f"   待处理: {stats['pending']}")
    print(f"   进行中: {stats['in_progress']}")
    print(f"   已完成: {stats['completed']}")
    print(f"   完成率: {stats['completion_rate']:.1f}%")


def main():
    print("=" * 60)
    print("   客户关系管理系统 (CRM System)")
    print("=" * 60)

    initialize_database()

    session = get_session()

    try:
        sample_data = create_sample_data(session)

        demonstrate_customer_flow(session, sample_data)
        demonstrate_budget_control(session, sample_data)
        demonstrate_contract_approval(session, sample_data)
        demonstrate_meeting_booking(session, sample_data)
        demonstrate_notification_system(session, sample_data)

        print("\n" + "=" * 60)
        print("演示完成！")
        print("=" * 60)

    except Exception as e:
        print(f"发生错误: {e}")
        import traceback
        traceback.print_exc()
        session.rollback()
    finally:
        session.close()


if __name__ == '__main__':
    main()
