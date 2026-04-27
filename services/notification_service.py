from datetime import date, datetime, timedelta
from typing import List, Optional, Dict, Any
from decimal import Decimal

from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func

from models import Message, Notification, Task, User, Customer, Contract, Lead
from config import TASK_STATUSES
from utils import EmailService


class MessageService:
    def __init__(self, session: Session):
        self.session = session

    def send_message(self, sender_id: int, receiver_id: int, title: str, content: str,
                      message_type: str = 'SYSTEM', related_type: str = None,
                      related_id: int = None) -> Message:
        message = Message(
            sender_id=sender_id,
            receiver_id=receiver_id,
            title=title,
            content=content,
            message_type=message_type,
            related_type=related_type,
            related_id=related_id,
        )
        self.session.add(message)
        self.session.commit()
        return message

    def send_system_message(self, receiver_id: int, title: str, content: str,
                            related_type: str = None, related_id: int = None) -> Message:
        system_user = self.session.query(User).filter(User.username == 'system').first()
        sender_id = system_user.id if system_user else None

        return self.send_message(
            sender_id=sender_id,
            receiver_id=receiver_id,
            title=title,
            content=content,
            message_type='SYSTEM',
            related_type=related_type,
            related_id=related_id,
        )

    def get_unread_messages(self, user_id: int) -> List[Message]:
        return self.session.query(Message).filter(
            Message.receiver_id == user_id,
            Message.is_read == False,
        ).order_by(Message.created_at.desc()).all()

    def get_all_messages(self, user_id: int) -> List[Message]:
        return self.session.query(Message).filter(
            Message.receiver_id == user_id,
        ).order_by(Message.created_at.desc()).all()

    def mark_as_read(self, message_id: int, user_id: int = None) -> bool:
        message = self.session.query(Message).filter(Message.id == message_id).first()
        if not message:
            return False

        if user_id and message.receiver_id != user_id:
            return False

        message.mark_as_read()
        self.session.commit()
        return True

    def mark_all_as_read(self, user_id: int) -> int:
        messages = self.get_unread_messages(user_id)
        for msg in messages:
            msg.mark_as_read()
        self.session.commit()
        return len(messages)

    def get_unread_count(self, user_id: int) -> int:
        return self.session.query(Message).filter(
            Message.receiver_id == user_id,
            Message.is_read == False,
        ).count()


class NotificationService:
    def __init__(self, session: Session):
        self.session = session
        self.email_service = EmailService()

    def create_notification(self, user_id: int, notification_type: str, title: str,
                            content: str, related_type: str = None, related_id: int = None,
                            scheduled_send_time: datetime = None) -> Notification:
        notification = Notification(
            user_id=user_id,
            notification_type=notification_type,
            title=title,
            content=content,
            related_type=related_type,
            related_id=related_id,
            scheduled_send_time=scheduled_send_time or datetime.now(),
        )
        self.session.add(notification)
        self.session.commit()
        return notification

    def check_and_send_birthday_notifications(self) -> Dict[str, Any]:
        customer_service = __import__('services.customer_service', fromlist=['CustomerService'])
        cs = customer_service.CustomerService(self.session)

        birthday_customers = cs.get_customers_with_birthday_today()

        sent_count = 0
        failed_count = 0
        results = []

        for customer in birthday_customers:
            if customer.email:
                email_sent = self.email_service.send_birthday_notification(customer)

                if customer.sales_person_id:
                    self.create_notification(
                        user_id=customer.sales_person_id,
                        notification_type='BIRTHDAY',
                        title=f'客户生日提醒：{customer.name}',
                        content=f'您的客户 {customer.name} 今天生日，请送上祝福！',
                        related_type='Customer',
                        related_id=customer.id,
                    )

                    message_service = MessageService(self.session)
                    message_service.send_system_message(
                        receiver_id=customer.sales_person_id,
                        title=f'客户生日提醒：{customer.name}',
                        content=f'您的客户 {customer.name} 今天生日，联系方式：{customer.phone or "未提供"}',
                        related_type='Customer',
                        related_id=customer.id,
                    )

                if email_sent:
                    sent_count += 1
                    results.append({'customer_id': customer.id, 'name': customer.name, 'status': 'sent'})
                else:
                    failed_count += 1
                    results.append({'customer_id': customer.id, 'name': customer.name, 'status': 'failed'})

        return {
            'total_customers': len(birthday_customers),
            'sent_count': sent_count,
            'failed_count': failed_count,
            'results': results,
        }

    def check_and_send_contract_expiry_notifications(self, days_before: int = 7) -> Dict[str, Any]:
        contract_service = __import__('services.contract_service', fromlist=['ContractService'])
        cs = contract_service.ContractService(self.session)

        expiring_contracts = cs.get_contracts_expiring_soon(days=days_before)

        sent_count = 0
        failed_count = 0
        results = []

        for contract in expiring_contracts:
            if contract.customer and contract.customer.email:
                email_sent = self.email_service.send_contract_expiry_notification(contract, days_before)

                if contract.sales_person_id:
                    self.create_notification(
                        user_id=contract.sales_person_id,
                        notification_type='CONTRACT_EXPIRY',
                        title=f'合同即将到期：{contract.contract_no}',
                        content=f'客户 {contract.customer.name if contract.customer else ""} 的合同 '
                               f'{contract.contract_no} 将于 {days_before} 天后到期。'
                               f'合同金额：¥{contract.amount:,}，到期日期：{contract.end_date}',
                        related_type='Contract',
                        related_id=contract.id,
                    )

                    message_service = MessageService(self.session)
                    message_service.send_system_message(
                        receiver_id=contract.sales_person_id,
                        title=f'合同到期提醒：{contract.contract_no}',
                        content=f'合同 {contract.title} ({contract.contract_no}) 将于 {days_before} 天后到期。'
                               f'请及时跟进续签事宜。',
                        related_type='Contract',
                        related_id=contract.id,
                    )

                if email_sent:
                    sent_count += 1
                    results.append({'contract_id': contract.id, 'contract_no': contract.contract_no, 'status': 'sent'})
                else:
                    failed_count += 1
                    results.append({'contract_id': contract.id, 'contract_no': contract.contract_no, 'status': 'failed'})

        return {
            'days_before': days_before,
            'total_contracts': len(expiring_contracts),
            'sent_count': sent_count,
            'failed_count': failed_count,
            'results': results,
        }

    def get_pending_notifications(self) -> List[Notification]:
        now = datetime.now()
        return self.session.query(Notification).filter(
            Notification.is_sent == False,
            Notification.scheduled_send_time <= now,
        ).all()

    def send_pending_notifications(self) -> int:
        pending = self.get_pending_notifications()
        for notification in pending:
            notification.mark_as_sent()
        self.session.commit()
        return len(pending)


class TaskService:
    def __init__(self, session: Session):
        self.session = session
        self.email_service = EmailService()

    def create_task(self, task_data: Dict[str, Any]) -> Task:
        task = Task(
            assignee_id=task_data.get('assignee_id'),
            creator_id=task_data.get('creator_id'),
            title=task_data.get('title'),
            description=task_data.get('description'),
            priority=task_data.get('priority', 'NORMAL'),
            status=task_data.get('status', 'PENDING'),
            due_date=task_data.get('due_date'),
            related_type=task_data.get('related_type'),
            related_id=task_data.get('related_id'),
        )
        self.session.add(task)
        self.session.commit()

        if task.assignee_email:
            self.email_service.send_task_reminder(task)

        return task

    def create_follow_up_task(self, lead_id: int = None, customer_id: int = None,
                               assignee_id: int = None, due_date: date = None,
                               title: str = None, description: str = None) -> Task:
        entity = None
        entity_name = ''
        entity_type = ''

        if lead_id:
            entity = self.session.query(Lead).filter(Lead.id == lead_id).first()
            if entity:
                entity_name = entity.name
                entity_type = 'Lead'
                if not assignee_id:
                    assignee_id = entity.sales_person_id

        if customer_id:
            entity = self.session.query(Customer).filter(Customer.id == customer_id).first()
            if entity:
                entity_name = entity.name
                entity_type = 'Customer'
                if not assignee_id:
                    assignee_id = entity.sales_person_id

        if not assignee_id:
            raise ValueError('必须指定任务负责人')

        return self.create_task({
            'assignee_id': assignee_id,
            'title': title or f'回访任务：{entity_name}',
            'description': description or f'请按时完成对 {entity_name} 的回访跟进。',
            'priority': 'HIGH',
            'due_date': due_date or (date.today() + timedelta(days=3)),
            'related_type': entity_type,
            'related_id': lead_id or customer_id,
        })

    def get_tasks_by_assignee(self, assignee_id: int, include_completed: bool = False) -> List[Task]:
        query = self.session.query(Task).filter(Task.assignee_id == assignee_id)
        if not include_completed:
            query = query.filter(Task.status != 'COMPLETED')
        return query.order_by(Task.due_date.asc(), Task.priority.desc()).all()

    def get_overdue_tasks(self) -> List[Task]:
        today = date.today()
        return self.session.query(Task).filter(
            Task.status.not_in(['COMPLETED']),
            Task.due_date < today,
        ).all()

    def update_task_status(self, task_id: int, new_status: str, comments: str = None) -> Optional[Task]:
        if new_status not in TASK_STATUSES:
            return None

        task = self.session.query(Task).filter(Task.id == task_id).first()
        if not task:
            return None

        task.status = new_status

        if new_status == 'COMPLETED':
            task.completed_at = datetime.now()

        self.session.commit()
        return task

    def complete_task(self, task_id: int) -> Optional[Task]:
        return self.update_task_status(task_id, 'COMPLETED')

    def check_and_send_task_reminders(self, days_before: int = 1) -> Dict[str, Any]:
        today = date.today()
        reminder_date = today + timedelta(days=days_before)

        tasks_to_remind = self.session.query(Task).filter(
            Task.status.not_in(['COMPLETED']),
            Task.due_date == reminder_date,
        ).all()

        sent_count = 0
        failed_count = 0

        for task in tasks_to_remind:
            if task.assignee_email:
                email_sent = self.email_service.send_task_reminder(task)
                if email_sent:
                    sent_count += 1
                else:
                    failed_count += 1

            notification_service = NotificationService(self.session)
            notification_service.create_notification(
                user_id=task.assignee_id,
                notification_type='TASK_REMINDER',
                title=f'任务提醒：{task.title}',
                content=f'您有一个任务即将到期。\n标题：{task.title}\n截止日期：{task.due_date}\n优先级：{task.priority}',
                related_type='Task',
                related_id=task.id,
            )

        overdue_tasks = self.get_overdue_tasks()
        for task in overdue_tasks:
            if task.status != 'OVERDUE':
                task.status = 'OVERDUE'

        self.session.commit()

        return {
            'days_before': days_before,
            'reminder_date': reminder_date.isoformat(),
            'tasks_to_remind': len(tasks_to_remind),
            'email_sent': sent_count,
            'email_failed': failed_count,
            'overdue_tasks_count': len(overdue_tasks),
        }

    def get_task_statistics(self, assignee_id: int = None) -> Dict[str, Any]:
        query = self.session.query(Task)
        if assignee_id:
            query = query.filter(Task.assignee_id == assignee_id)

        tasks = query.all()

        status_counts = {}
        for t in tasks:
            status_name = t.status_name
            status_counts[status_name] = status_counts.get(status_name, 0) + 1

        pending = sum(1 for t in tasks if t.status == 'PENDING')
        in_progress = sum(1 for t in tasks if t.status == 'IN_PROGRESS')
        completed = sum(1 for t in tasks if t.status == 'COMPLETED')
        overdue = sum(1 for t in tasks if t.is_overdue())

        return {
            'total_tasks': len(tasks),
            'pending': pending,
            'in_progress': in_progress,
            'completed': completed,
            'overdue': overdue,
            'status_counts': status_counts,
            'completion_rate': (completed / len(tasks) * 100) if len(tasks) > 0 else 0,
        }
