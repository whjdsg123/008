import re
from decimal import Decimal
from difflib import SequenceMatcher
from django.utils import timezone
from django.db.models import Q
from crm.models import Contract
from sales.models import DuplicateCheckRule, DuplicateCheckLog
from core.models import User


class ContractDuplicateChecker:
    
    @staticmethod
    def normalize_text(text):
        if not text:
            return ''
        text = str(text).strip()
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'[^\w\s\u4e00-\u9fff]', '', text)
        return text.lower()
    
    @staticmethod
    def normalize_phone(phone):
        if not phone:
            return ''
        phone = str(phone).strip()
        phone = re.sub(r'[\s\-().]', '', phone)
        return phone
    
    @staticmethod
    def normalize_amount(amount):
        if amount is None:
            return None
        if isinstance(amount, str):
            amount = amount.replace(',', '').strip()
            try:
                return Decimal(amount)
            except:
                return None
        return Decimal(str(amount))
    
    @staticmethod
    def calculate_similarity(str1, str2):
        if not str1 or not str2:
            return 0.0
        norm1 = ContractDuplicateChecker.normalize_text(str1)
        norm2 = ContractDuplicateChecker.normalize_text(str2)
        
        if norm1 == norm2:
            return 1.0
        
        return SequenceMatcher(None, norm1, norm2).ratio()
    
    @staticmethod
    def is_amount_similar(amt1, amt2, tolerance=0.05):
        if amt1 is None or amt2 is None:
            return False
        
        norm1 = ContractDuplicateChecker.normalize_amount(amt1)
        norm2 = ContractDuplicateChecker.normalize_amount(amt2)
        
        if norm1 is None or norm2 is None:
            return False
        
        if norm1 == norm2:
            return True
        
        diff = abs(norm1 - norm2)
        max_val = max(abs(norm1), abs(norm2))
        
        if max_val == 0:
            return False
        
        return (diff / max_val) <= tolerance
    
    @staticmethod
    def is_phone_similar(phone1, phone2):
        norm1 = ContractDuplicateChecker.normalize_phone(phone1)
        norm2 = ContractDuplicateChecker.normalize_phone(phone2)
        
        if not norm1 or not norm2:
            return False
        
        if norm1 == norm2:
            return True
        
        if len(norm1) >= 7 and len(norm2) >= 7:
            if norm1[-7:] == norm2[-7:]:
                return True
        
        return False
    
    @staticmethod
    def build_match_query(contract, rules=None):
        query = Q()
        
        if rules is None:
            rules = DuplicateCheckRule.objects.filter(is_active=True).order_by('-priority')
        
        for rule in rules:
            rule_query = Q()
            match_fields = rule.match_fields
            
            if not match_fields:
                continue
            
            for field in match_fields:
                if field == 'customer_name' and contract.customer:
                    name = contract.customer.name
                    if name:
                        rule_query |= Q(customer__name__icontains=name)
                        rule_query |= Q(customer__name=name)
                
                elif field == 'customer_phone':
                    if contract.contact_phone:
                        phone = contract.contact_phone
                        rule_query |= Q(contact_phone__icontains=phone)
                    if contract.customer and contract.customer.phone:
                        phone = contract.customer.phone
                        rule_query |= Q(customer__phone__icontains=phone)
                    if contract.customer and contract.customer.mobile:
                        phone = contract.customer.mobile
                        rule_query |= Q(customer__mobile__icontains=phone)
                
                elif field == 'customer_email':
                    if contract.customer and contract.customer.email:
                        email = contract.customer.email
                        rule_query |= Q(customer__email=email)
                
                elif field == 'contract_amount':
                    if contract.amount:
                        amount = contract.amount
                        lower = amount * Decimal('0.95')
                        upper = amount * Decimal('1.05')
                        rule_query |= Q(amount__gte=lower, amount__lte=upper)
                
                elif field == 'achievement_date':
                    if contract.sign_date:
                        rule_query |= Q(sign_date=contract.sign_date)
                
                elif field == 'product_name':
                    if contract.name:
                        rule_query |= Q(name__icontains=contract.name)
                
                elif field == 'salesperson':
                    if contract.salesperson:
                        rule_query |= Q(salesperson=contract.salesperson)
            
            if rule_query:
                query |= rule_query
        
        query &= ~Q(pk=contract.pk)
        
        return query
    
    @staticmethod
    def check_duplicate(contract, rules=None, user=None):
        if rules is None:
            rules = list(DuplicateCheckRule.objects.filter(is_active=True).order_by('-priority'))
        
        if not rules:
            default_rule = type('obj', (object,), {
                'match_fields': ['customer_name', 'contract_amount', 'achievement_date'],
                'similarity_threshold': Decimal('0.8'),
                'name': '默认规则'
            })
            rules = [default_rule]
        
        query = ContractDuplicateChecker.build_match_query(contract, rules)
        
        potential_duplicates = list(Contract.objects.filter(
            query
        ).select_related('customer', 'salesperson', 'sales_region'))
        
        duplicate_results = []
        highest_similarity = 0.0
        is_duplicate = False
        
        for potential in potential_duplicates:
            match_details = {}
            total_score = 0.0
            match_count = 0
            
            for rule in rules:
                rule_score = 0.0
                rule_matches = {}
                
                for field in rule.match_fields:
                    field_score = 0.0
                    
                    if field == 'customer_name' and contract.customer and potential.customer:
                        field_score = ContractDuplicateChecker.calculate_similarity(
                            contract.customer.name,
                            potential.customer.name
                        )
                        if field_score > 0:
                            rule_matches['customer_name'] = {
                                'score': float(field_score),
                                'value1': contract.customer.name,
                                'value2': potential.customer.name
                            }
                    
                    elif field == 'customer_phone':
                        has_match = False
                        phones1 = [
                            contract.contact_phone,
                            contract.customer.phone if contract.customer else None,
                            contract.customer.mobile if contract.customer else None
                        ]
                        phones2 = [
                            potential.contact_phone,
                            potential.customer.phone if potential.customer else None,
                            potential.customer.mobile if potential.customer else None
                        ]
                        
                        for p1 in phones1:
                            if not p1:
                                continue
                            for p2 in phones2:
                                if not p2:
                                    continue
                                if ContractDuplicateChecker.is_phone_similar(p1, p2):
                                    has_match = True
                                    field_score = 1.0
                                    rule_matches['customer_phone'] = {
                                        'score': float(field_score),
                                        'value1': p1,
                                        'value2': p2
                                    }
                                    break
                            if has_match:
                                break
                    
                    elif field == 'contract_amount':
                        if contract.amount and potential.amount:
                            if ContractDuplicateChecker.is_amount_similar(contract.amount, potential.amount):
                                field_score = 1.0
                                rule_matches['contract_amount'] = {
                                    'score': float(field_score),
                                    'value1': float(contract.amount),
                                    'value2': float(potential.amount)
                                }
                    
                    elif field == 'achievement_date':
                        if contract.sign_date and potential.sign_date:
                            if contract.sign_date == potential.sign_date:
                                field_score = 1.0
                                rule_matches['achievement_date'] = {
                                    'score': float(field_score),
                                    'value1': str(contract.sign_date),
                                    'value2': str(potential.sign_date)
                                }
                    
                    elif field == 'product_name':
                        if contract.name and potential.name:
                            field_score = ContractDuplicateChecker.calculate_similarity(
                                contract.name,
                                potential.name
                            )
                            if field_score > 0:
                                rule_matches['product_name'] = {
                                    'score': float(field_score),
                                    'value1': contract.name,
                                    'value2': potential.name
                                }
                    
                    elif field == 'salesperson':
                        if contract.salesperson and potential.salesperson:
                            if contract.salesperson == potential.salesperson:
                                field_score = 1.0
                                rule_matches['salesperson'] = {
                                    'score': float(field_score),
                                    'value1': str(contract.salesperson),
                                    'value2': str(potential.salesperson)
                                }
                    
                    if field_score > 0:
                        rule_score += field_score
                        match_count += 1
                
                if rule_matches:
                    threshold = float(rule.similarity_threshold) if hasattr(rule, 'similarity_threshold') else 0.8
                    avg_score = rule_score / len(rule_matches) if rule_matches else 0
                    
                    match_details = {
                        'rule': rule.name if hasattr(rule, 'name') else '默认规则',
                        'threshold': threshold,
                        'average_score': float(avg_score),
                        'fields': rule_matches,
                        'is_duplicate': avg_score >= threshold
                    }
                    
                    if avg_score > highest_similarity:
                        highest_similarity = avg_score
                    
                    if avg_score >= threshold:
                        is_duplicate = True
                    
                    duplicate_results.append({
                        'contract': potential,
                        'match_details': match_details,
                        'similarity_score': Decimal(str(round(avg_score, 4)))
                    })
        
        return {
            'is_duplicate': is_duplicate,
            'highest_similarity': highest_similarity,
            'potential_duplicates': duplicate_results,
            'checked_at': timezone.now()
        }
    
    @staticmethod
    def log_duplicate_check(contract, check_result, user=None):
        logs = []
        
        for result in check_result.get('potential_duplicates', []):
            log = DuplicateCheckLog.objects.create(
                achievement=None,
                potential_duplicate=None,
                similarity_score=result['similarity_score'],
                match_details=result['match_details'],
                is_confirmed_duplicate=check_result['is_duplicate'],
                confirmed_by=user if check_result['is_duplicate'] else None,
                confirmed_at=timezone.now() if check_result['is_duplicate'] else None
            )
            logs.append(log)
        
        return logs
    
    @staticmethod
    def auto_check_and_mark(contract, user=None):
        check_result = ContractDuplicateChecker.check_duplicate(contract, user=user)
        
        contract.is_duplicate_checked = True
        contract.duplicate_check_date = timezone.now()
        contract.is_duplicate = check_result['is_duplicate']
        
        if check_result['potential_duplicates']:
            result_summary = []
            for result in check_result['potential_duplicates']:
                contract_info = result['contract']
                summary = f"合同ID: {contract_info.id}, 客户: {contract_info.customer.name if contract_info.customer else 'N/A'}, 金额: {contract_info.amount}, 相似度: {result['similarity_score']:.2%}"
                result_summary.append(summary)
            
            contract.duplicate_check_result = "查重结果:\n" + "\n".join(result_summary)
        else:
            contract.duplicate_check_result = "未发现重复合同"
        
        contract.save(update_fields=[
            'is_duplicate_checked', 'duplicate_check_date',
            'is_duplicate', 'duplicate_check_result', 'updated_at'
        ])
        
        return {
            'contract': contract,
            'check_result': check_result
        }
    
    @staticmethod
    def find_duplicates_in_batch(contract_ids):
        contracts = Contract.objects.filter(id__in=contract_ids).select_related('customer')
        
        results = []
        for contract in contracts:
            check_result = ContractDuplicateChecker.check_duplicate(contract)
            results.append({
                'contract': contract,
                'is_duplicate': check_result['is_duplicate'],
                'similarity': check_result['highest_similarity'],
                'potential_duplicates': len(check_result['potential_duplicates'])
            })
        
        return results
    
    @staticmethod
    def get_duplicate_groups(contracts=None, similarity_threshold=0.85):
        if contracts is None:
            contracts = list(Contract.objects.select_related('customer').all())
        
        groups = []
        visited = set()
        
        for i, c1 in enumerate(contracts):
            if i in visited:
                continue
            
            group = [c1]
            visited.add(i)
            
            for j, c2 in enumerate(contracts):
                if j <= i or j in visited:
                    continue
                
                similarity = ContractDuplicateChecker.calculate_contract_similarity(c1, c2)
                
                if similarity >= similarity_threshold:
                    group.append(c2)
                    visited.add(j)
            
            if len(group) > 1:
                groups.append({
                    'contracts': group,
                    'average_similarity': ContractDuplicateChecker.calculate_group_similarity(group)
                })
        
        return groups
    
    @staticmethod
    def calculate_contract_similarity(c1, c2):
        scores = []
        weights = []
        
        if c1.customer and c2.customer:
            name_sim = ContractDuplicateChecker.calculate_similarity(
                c1.customer.name, c2.customer.name
            )
            scores.append(name_sim)
            weights.append(2.0)
            
            if c1.customer.phone and c2.customer.phone:
                if ContractDuplicateChecker.is_phone_similar(c1.customer.phone, c2.customer.phone):
                    scores.append(1.0)
                    weights.append(1.5)
            
            if c1.customer.mobile and c2.customer.mobile:
                if ContractDuplicateChecker.is_phone_similar(c1.customer.mobile, c2.customer.mobile):
                    scores.append(1.0)
                    weights.append(1.5)
        
        if c1.amount and c2.amount:
            if ContractDuplicateChecker.is_amount_similar(c1.amount, c2.amount):
                scores.append(1.0)
                weights.append(2.5)
        
        if c1.sign_date and c2.sign_date:
            if c1.sign_date == c2.sign_date:
                scores.append(1.0)
                weights.append(1.0)
        
        if c1.name and c2.name:
            name_sim = ContractDuplicateChecker.calculate_similarity(c1.name, c2.name)
            scores.append(name_sim)
            weights.append(1.5)
        
        if c1.salesperson and c2.salesperson:
            if c1.salesperson == c2.salesperson:
                scores.append(1.0)
                weights.append(0.5)
        
        if not scores:
            return 0.0
        
        total_weight = sum(weights)
        weighted_sum = sum(s * w for s, w in zip(scores, weights))
        
        return weighted_sum / total_weight
    
    @staticmethod
    def calculate_group_similarity(group):
        if len(group) < 2:
            return 1.0
        
        similarities = []
        for i, c1 in enumerate(group):
            for c2 in group[i+1:]:
                sim = ContractDuplicateChecker.calculate_contract_similarity(c1, c2)
                similarities.append(sim)
        
        return sum(similarities) / len(similarities) if similarities else 0.0
