from datetime import date, datetime
from typing import List, Optional, Dict, Any
from decimal import Decimal

from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from models import Lead, Customer, FollowUpRecord, AfterSalesService, User
from config import LEAD_STATUSES, CUSTOMER_STATUSES


class LeadService:
    def __init__(self, session: Session):
        self.session = session

    def import_leads(self, leads_data: List[Dict[str, Any]], sales_person_id: int = None) -> List[Lead]:
        leads = []
        for data in leads_data:
            lead = Lead(
                name=data.get('name'),
                phone=data.get('phone'),
                email=data.get('email'),
                company=data.get('company'),
                position=data.get('position'),
                address=data.get('address'),
                source=data.get('source', '手动录入'),
                status=data.get('status', 'NEW'),
                level=data.get('level', 'NORMAL'),
                expected_amount=Decimal(str(data.get('expected_amount', 0))),
                sales_person_id=sales_person_id or data.get('sales_person_id'),
                remarks=data.get('remarks'),
            )
            self.session.add(lead)
            leads.append(lead)
        self.session.commit()
        return leads

    def update_lead_status(self, lead_id: int, new_status: str, remarks: str = None) -> Optional[Lead]:
        lead = self.session.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return None

        if new_status not in LEAD_STATUSES:
            return None

        lead.status = new_status
        if remarks:
            lead.remarks = remarks

        self.session.commit()
        return lead

    def assign_lead(self, lead_id: int, sales_person_id: int) -> Optional[Lead]:
        lead = self.session.query(Lead).filter(Lead.id == lead_id).first()
        sales_person = self.session.query(User).filter(User.id == sales_person_id).first()

        if not lead or not sales_person:
            return None

        lead.sales_person_id = sales_person_id
        self.session.commit()
        return lead

    def convert_to_customer(self, lead_id: int, extra_data: Dict[str, Any] = None) -> Optional[Customer]:
        lead = self.session.query(Lead).filter(Lead.id == lead_id).first()

        if not lead or not lead.can_convert():
            return None

        extra_data = extra_data or {}
        customer = Customer(
            name=lead.name,
            phone=lead.phone,
            email=lead.email,
            company=lead.company,
            position=lead.position,
            address=lead.address,
            birthday=extra_data.get('birthday'),
            status='POTENTIAL',
            level=lead.level,
            credit_rating=extra_data.get('credit_rating', 'A'),
            sales_person_id=lead.sales_person_id,
            remarks=extra_data.get('remarks', lead.remarks),
            is_vip=extra_data.get('is_vip', False),
        )
        self.session.add(customer)
        self.session.flush()

        lead.is_converted = True
        lead.converted_customer_id = customer.id
        lead.status = 'CONVERTED'

        self.session.commit()
        return customer

    def get_leads_by_status(self, status: str) -> List[Lead]:
        return self.session.query(Lead).filter(Lead.status == status).all()

    def get_leads_by_sales_person(self, sales_person_id: int) -> List[Lead]:
        return self.session.query(Lead).filter(Lead.sales_person_id == sales_person_id).all()

    def search_leads(self, keyword: str) -> List[Lead]:
        return self.session.query(Lead).filter(
            or_(
                Lead.name.like(f'%{keyword}%'),
                Lead.company.like(f'%{keyword}%'),
                Lead.phone.like(f'%{keyword}%'),
                Lead.email.like(f'%{keyword}%'),
            )
        ).all()


class CustomerService:
    def __init__(self, session: Session):
        self.session = session

    def create_customer(self, customer_data: Dict[str, Any]) -> Customer:
        customer = Customer(
            name=customer_data.get('name'),
            phone=customer_data.get('phone'),
            email=customer_data.get('email'),
            company=customer_data.get('company'),
            position=customer_data.get('position'),
            address=customer_data.get('address'),
            birthday=customer_data.get('birthday'),
            status=customer_data.get('status', 'POTENTIAL'),
            level=customer_data.get('level', 'NORMAL'),
            credit_rating=customer_data.get('credit_rating', 'A'),
            sales_person_id=customer_data.get('sales_person_id'),
            remarks=customer_data.get('remarks'),
            is_vip=customer_data.get('is_vip', False),
        )
        self.session.add(customer)
        self.session.commit()
        return customer

    def update_customer(self, customer_id: int, update_data: Dict[str, Any]) -> Optional[Customer]:
        customer = self.session.query(Customer).filter(Customer.id == customer_id).first()
        if not customer:
            return None

        for key, value in update_data.items():
            if hasattr(customer, key) and key not in ['id', 'created_at', 'updated_at']:
                setattr(customer, key, value)

        self.session.commit()
        return customer

    def update_customer_status(self, customer_id: int, new_status: str) -> Optional[Customer]:
        if new_status not in CUSTOMER_STATUSES:
            return None

        customer = self.session.query(Customer).filter(Customer.id == customer_id).first()
        if not customer:
            return None

        customer.status = new_status
        self.session.commit()
        return customer

    def get_customer_by_id(self, customer_id: int) -> Optional[Customer]:
        return self.session.query(Customer).filter(Customer.id == customer_id).first()

    def get_customers_by_status(self, status: str) -> List[Customer]:
        return self.session.query(Customer).filter(Customer.status == status).all()

    def get_customers_by_sales_person(self, sales_person_id: int) -> List[Customer]:
        return self.session.query(Customer).filter(Customer.sales_person_id == sales_person_id).all()

    def get_vip_customers(self) -> List[Customer]:
        return self.session.query(Customer).filter(Customer.is_vip == True).all()

    def get_customers_with_birthday_today(self) -> List[Customer]:
        today = date.today()
        return self.session.query(Customer).filter(
            Customer.birthday != None,
            Customer.birthday.month == today.month,
            Customer.birthday.day == today.day,
        ).all()

    def search_customers(self, keyword: str) -> List[Customer]:
        return self.session.query(Customer).filter(
            or_(
                Customer.name.like(f'%{keyword}%'),
                Customer.company.like(f'%{keyword}%'),
                Customer.phone.like(f'%{keyword}%'),
                Customer.email.like(f'%{keyword}%'),
            )
        ).all()


class FollowUpService:
    def __init__(self, session: Session):
        self.session = session

    def add_follow_up(self, follow_up_data: Dict[str, Any]) -> FollowUpRecord:
        record = FollowUpRecord(
            lead_id=follow_up_data.get('lead_id'),
            customer_id=follow_up_data.get('customer_id'),
            contact_date=follow_up_data.get('contact_date', date.today()),
            contact_way=follow_up_data.get('contact_way'),
            content=follow_up_data.get('content'),
            result=follow_up_data.get('result'),
            next_follow_date=follow_up_data.get('next_follow_date'),
            sales_person_id=follow_up_data.get('sales_person_id'),
            is_important=follow_up_data.get('is_important', False),
            attachments=follow_up_data.get('attachments'),
        )
        self.session.add(record)

        if record.lead_id:
            lead = self.session.query(Lead).filter(Lead.id == record.lead_id).first()
            if lead:
                lead.last_contact_date = record.contact_date
                if record.next_follow_date:
                    lead.next_follow_date = record.next_follow_date

        if record.customer_id:
            customer = self.session.query(Customer).filter(Customer.id == record.customer_id).first()
            if customer:
                customer.last_contact_date = record.contact_date
                if record.next_follow_date:
                    customer.next_follow_date = record.next_follow_date

        self.session.commit()
        return record

    def get_follow_ups_by_lead(self, lead_id: int) -> List[FollowUpRecord]:
        return self.session.query(FollowUpRecord).filter(
            FollowUpRecord.lead_id == lead_id
        ).order_by(FollowUpRecord.contact_date.desc()).all()

    def get_follow_ups_by_customer(self, customer_id: int) -> List[FollowUpRecord]:
        return self.session.query(FollowUpRecord).filter(
            FollowUpRecord.customer_id == customer_id
        ).order_by(FollowUpRecord.contact_date.desc()).all()

    def get_pending_follow_ups(self, sales_person_id: int = None) -> List[FollowUpRecord]:
        today = date.today()
        query = self.session.query(FollowUpRecord).filter(
            FollowUpRecord.next_follow_date >= today
        )
        if sales_person_id:
            query = query.filter(FollowUpRecord.sales_person_id == sales_person_id)
        return query.order_by(FollowUpRecord.next_follow_date).all()


class AfterSalesService:
    def __init__(self, session: Session):
        self.session = session

    def create_service(self, service_data: Dict[str, Any]) -> AfterSalesService:
        service = AfterSalesService(
            customer_id=service_data.get('customer_id'),
            contract_id=service_data.get('contract_id'),
            service_type=service_data.get('service_type'),
            service_date=service_data.get('service_date', date.today()),
            service_content=service_data.get('service_content'),
            service_person=service_data.get('service_person'),
            result=service_data.get('result'),
            satisfaction=service_data.get('satisfaction', 5),
            remarks=service_data.get('remarks'),
            is_resolved=service_data.get('is_resolved', True),
        )
        self.session.add(service)
        self.session.commit()
        return service

    def get_services_by_customer(self, customer_id: int) -> List[AfterSalesService]:
        return self.session.query(AfterSalesService).filter(
            AfterSalesService.customer_id == customer_id
        ).order_by(AfterSalesService.service_date.desc()).all()

    def get_services_by_contract(self, contract_id: int) -> List[AfterSalesService]:
        return self.session.query(AfterSalesService).filter(
            AfterSalesService.contract_id == contract_id
        ).order_by(AfterSalesService.service_date.desc()).all()

    def get_unresolved_services(self) -> List[AfterSalesService]:
        return self.session.query(AfterSalesService).filter(
            AfterSalesService.is_resolved == False
        ).all()

    def update_satisfaction(self, service_id: int, satisfaction: int) -> Optional[AfterSalesService]:
        service = self.session.query(AfterSalesService).filter(AfterSalesService.id == service_id).first()
        if not service:
            return None

        if 1 <= satisfaction <= 5:
            service.satisfaction = satisfaction
            self.session.commit()
        return service
