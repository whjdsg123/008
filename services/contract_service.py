from datetime import date, datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
from decimal import Decimal
import uuid

from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from models import Contract, Customer, User
from config import CONTRACT_STATUSES


class ContractService:
    def __init__(self, session: Session):
        self.session = session

    def _generate_contract_no(self) -> str:
        today = date.today()
        date_str = today.strftime('%Y%m%d')
        uuid_str = str(uuid.uuid4())[:6].upper()
        return f'CT-{date_str}-{uuid_str}'

    def create_contract(self, contract_data: Dict[str, Any]) -> Contract:
        contract = Contract(
            contract_no=self._generate_contract_no(),
            customer_id=contract_data.get('customer_id'),
            sales_person_id=contract_data.get('sales_person_id'),
            title=contract_data.get('title'),
            amount=Decimal(str(contract_data.get('amount', 0))),
            start_date=contract_data.get('start_date', date.today()),
            end_date=contract_data.get('end_date'),
            status='DRAFT',
            payment_method=contract_data.get('payment_method'),
            product_description=contract_data.get('product_description'),
            special_terms=contract_data.get('special_terms'),
            remarks=contract_data.get('remarks'),
        )
        self.session.add(contract)
        self.session.commit()
        return contract

    def submit_contract(self, contract_id: int) -> Dict[str, Any]:
        contract = self.session.query(Contract).filter(Contract.id == contract_id).first()
        if not contract:
            return {'success': False, 'message': '合同不存在'}

        if not contract.can_submit():
            return {'success': False, 'message': f'当前状态{contract.status_name}无法提交'}

        contract.status = 'SUBMITTED'
        contract.submitted_at = datetime.now()
        self.session.commit()

        duplicate_result = self._check_duplicate(contract)

        contract.duplicate_check_result = duplicate_result.get('message', '')
        contract.is_duplicate = duplicate_result.get('is_duplicate', False)
        contract.duplicate_checked_at = datetime.now()

        if contract.is_duplicate:
            contract.status = 'DUPLICATE_CHECKED'
            self.session.commit()
            return {
                'success': True,
                'message': '合同提交成功，但检测到潜在重复，请查看详情',
                'contract_id': contract.id,
                'contract_no': contract.contract_no,
                'is_duplicate': True,
                'duplicate_info': duplicate_result.get('duplicates', []),
                'next_step': '需销售总监确认是否重复',
            }
        else:
            contract.status = 'PENDING_REVIEW'
            self.session.commit()
            return {
                'success': True,
                'message': '合同提交成功，查重通过，等待审核',
                'contract_id': contract.id,
                'contract_no': contract.contract_no,
                'is_duplicate': False,
                'next_step': '等待销售总监审核',
            }

    def _check_duplicate(self, contract: Contract) -> Dict[str, Any]:
        duplicates = []

        existing = self.session.query(Contract).filter(
            Contract.id != contract.id,
            Contract.status.not_in(['REJECTED', 'EXPIRED']),
        )

        same_customer = existing.filter(
            Contract.customer_id == contract.customer_id,
        ).all()

        for ec in same_customer:
            if (abs(ec.amount - contract.amount) / contract.amount) < 0.1:
                duplicates.append({
                    'type': '客户+金额相似',
                    'contract_id': ec.id,
                    'contract_no': ec.contract_no,
                    'amount': float(ec.amount),
                    'status': ec.status_name,
                    'similarity': '金额相似度90%以上',
                })

        same_title = existing.filter(
            Contract.title.like(f'%{contract.title}%'),
        ).all()

        for ec in same_title:
            if ec.id not in [d['contract_id'] for d in duplicates]:
                duplicates.append({
                    'type': '合同标题相似',
                    'contract_id': ec.id,
                    'contract_no': ec.contract_no,
                    'amount': float(ec.amount),
                    'status': ec.status_name,
                    'similarity': '标题包含相同关键词',
                })

        date_overlap = existing.filter(
            Contract.start_date <= contract.end_date,
            Contract.end_date >= contract.start_date,
        ).all()

        for ec in date_overlap:
            if ec.id not in [d['contract_id'] for d in duplicates]:
                if ec.customer_id == contract.customer_id:
                    duplicates.append({
                        'type': '同一客户日期重叠',
                        'contract_id': ec.id,
                        'contract_no': ec.contract_no,
                        'amount': float(ec.amount),
                        'status': ec.status_name,
                        'similarity': f'合同期间重叠: {ec.start_date} ~ {ec.end_date}',
                    })

        if duplicates:
            return {
                'is_duplicate': True,
                'message': f'检测到{len(duplicates)}个潜在重复合同',
                'duplicates': duplicates,
            }
        else:
            return {
                'is_duplicate': False,
                'message': '未检测到重复合同',
                'duplicates': [],
            }

    def review_contract(self, contract_id: int, reviewer_id: int, approved: bool,
                        is_duplicate_confirmed: bool = None, comments: str = None) -> Dict[str, Any]:
        contract = self.session.query(Contract).filter(Contract.id == contract_id).first()
        if not contract:
            return {'success': False, 'message': '合同不存在'}

        reviewer = self.session.query(User).filter(User.id == reviewer_id).first()
        if not reviewer or not reviewer.is_director:
            return {'success': False, 'message': '只有销售总监可以审核合同'}

        if contract.status == 'DUPLICATE_CHECKED':
            if is_duplicate_confirmed is None:
                return {'success': False, 'message': '需确认是否为重复合同'}

            if is_duplicate_confirmed:
                contract.status = 'REJECTED'
                contract.reviewer_id = reviewer_id
                contract.reviewed_at = datetime.now()
                contract.review_comments = f'确认重复合同，已拒绝。{comments or ""}'
                self.session.commit()
                return {
                    'success': True,
                    'message': '已确认为重复合同，审核拒绝',
                    'contract_id': contract.id,
                    'new_status': contract.status_name,
                }
            else:
                contract.status = 'PENDING_REVIEW'
                contract.review_comments = f'确认非重复合同，进入审核流程。{comments or ""}'
                self.session.commit()

        if contract.status != 'PENDING_REVIEW':
            return {'success': False, 'message': f'当前状态{contract.status_name}无法审核'}

        contract.reviewer_id = reviewer_id
        contract.reviewed_at = datetime.now()
        contract.review_comments = comments

        if approved:
            contract.status = 'APPROVED'
            self.session.commit()
            return {
                'success': True,
                'message': '合同审核通过',
                'contract_id': contract.id,
                'contract_no': contract.contract_no,
                'new_status': contract.status_name,
            }
        else:
            contract.status = 'REJECTED'
            self.session.commit()
            return {
                'success': True,
                'message': '合同审核拒绝',
                'contract_id': contract.id,
                'new_status': contract.status_name,
            }

    def sign_contract(self, contract_id: int) -> Dict[str, Any]:
        contract = self.session.query(Contract).filter(Contract.id == contract_id).first()
        if not contract:
            return {'success': False, 'message': '合同不存在'}

        if contract.status != 'APPROVED':
            return {'success': False, 'message': f'当前状态{contract.status_name}无法签署'}

        contract.status = 'SIGNED'
        contract.signed_at = datetime.now()

        if contract.customer_id:
            customer = self.session.query(Customer).filter(Customer.id == contract.customer_id).first()
            if customer:
                customer.total_amount += contract.amount
                customer.total_orders += 1
                customer.status = 'SIGNED'

        self.session.commit()

        return {
            'success': True,
            'message': '合同已签署，客户状态已更新',
            'contract_id': contract.id,
            'contract_no': contract.contract_no,
            'signed_at': contract.signed_at.isoformat(),
        }

    def get_contract_by_id(self, contract_id: int) -> Optional[Contract]:
        return self.session.query(Contract).filter(Contract.id == contract_id).first()

    def get_contract_by_no(self, contract_no: str) -> Optional[Contract]:
        return self.session.query(Contract).filter(Contract.contract_no == contract_no).first()

    def get_contracts_by_customer(self, customer_id: int) -> List[Contract]:
        return self.session.query(Contract).filter(
            Contract.customer_id == customer_id
        ).order_by(Contract.created_at.desc()).all()

    def get_contracts_by_sales_person(self, sales_person_id: int) -> List[Contract]:
        return self.session.query(Contract).filter(
            Contract.sales_person_id == sales_person_id
        ).order_by(Contract.created_at.desc()).all()

    def get_contracts_by_status(self, status: str) -> List[Contract]:
        return self.session.query(Contract).filter(
            Contract.status == status
        ).order_by(Contract.created_at.desc()).all()

    def get_pending_review_contracts(self) -> List[Contract]:
        return self.session.query(Contract).filter(
            Contract.status.in_(['PENDING_REVIEW', 'DUPLICATE_CHECKED'])
        ).order_by(Contract.submitted_at).all()

    def get_contracts_expiring_soon(self, days: int = 30) -> List[Contract]:
        target_date = date.today() + timedelta(days=days)
        return self.session.query(Contract).filter(
            Contract.status == 'SIGNED',
            Contract.end_date <= target_date,
            Contract.end_date >= date.today(),
        ).order_by(Contract.end_date).all()

    def get_contract_summary(self, start_date: date = None, end_date: date = None) -> Dict[str, Any]:
        query = self.session.query(Contract)

        if start_date:
            query = query.filter(Contract.created_at >= start_date)
        if end_date:
            query = query.filter(Contract.created_at <= end_date)

        contracts = query.all()

        total_amount = sum(c.amount for c in contracts)
        signed_amount = sum(c.amount for c in contracts if c.status == 'SIGNED')
        approved_amount = sum(c.amount for c in contracts if c.status == 'APPROVED')

        status_counts = {}
        for c in contracts:
            status_name = c.status_name
            status_counts[status_name] = status_counts.get(status_name, 0) + 1

        return {
            'total_count': len(contracts),
            'total_amount': float(total_amount),
            'signed_amount': float(signed_amount),
            'approved_amount': float(approved_amount),
            'status_counts': status_counts,
            'conversion_rate': (signed_amount / total_amount * 100) if total_amount > 0 else 0,
        }
