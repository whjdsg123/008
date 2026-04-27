import csv
import io
from datetime import datetime
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from .models import Lead, Source, Industry, SalesRegion, User


class LeadImporter:
    REQUIRED_FIELDS = ['name']
    
    FIELD_MAPPING = {
        '客户名称': 'name',
        '名称': 'name',
        '公司名称': 'name',
        '联系人': 'contact_person',
        '对接人': 'contact_person',
        '电话': 'phone',
        '固定电话': 'phone',
        '手机号': 'mobile',
        '手机': 'mobile',
        '邮箱': 'email',
        'Email': 'email',
        '地址': 'address',
        '所在地址': 'address',
        '来源': 'source',
        '客户来源': 'source',
        '行业': 'industry',
        '所属行业': 'industry',
        '区域': 'sales_region',
        '销售区域': 'sales_region',
        '分配给': 'assigned_to',
        '负责人': 'assigned_to',
        '状态': 'status',
        '优先级': 'priority',
        '预估预算': 'estimated_budget',
        '预算': 'estimated_budget',
        '需求描述': 'description',
        '描述': 'description',
        '备注': 'remarks',
    }
    
    STATUS_MAPPING = {
        '新线索': 'new',
        '新': 'new',
        '已联系': 'contacted',
        '跟进中': 'following',
        '跟进': 'following',
        '已确认': 'qualified',
        '确认': 'qualified',
        '已转化': 'converted',
        '转化': 'converted',
        '已流失': 'lost',
        '流失': 'lost',
    }
    
    PRIORITY_MAPPING = {
        '高': 'high',
        '中': 'medium',
        '低': 'low',
    }
    
    def __init__(self, request=None):
        self.request = request
        self.errors = []
        self.warnings = []
        self.imported_count = 0
        self.updated_count = 0
        self.skipped_count = 0
        self.cache = {
            'sources': {},
            'industries': {},
            'regions': {},
            'users': {},
        }
    
    def _cache_lookups(self):
        for source in Source.objects.all():
            self.cache['sources'][source.name] = source
            self.cache['sources'][source.code] = source
        
        for industry in Industry.objects.all():
            self.cache['industries'][industry.name] = industry
            self.cache['industries'][industry.code] = industry
        
        for region in SalesRegion.objects.filter(is_active=True):
            self.cache['regions'][region.name] = region
            self.cache['regions'][region.code] = region
        
        for user in User.objects.filter(is_active=True):
            self.cache['users'][user.username] = user
            if user.get_full_name():
                self.cache['users'][user.get_full_name()] = user
    
    def import_from_csv(self, file_content, encoding='utf-8'):
        if isinstance(file_content, bytes):
            file_content = file_content.decode(encoding)
        
        reader = csv.DictReader(io.StringIO(file_content))
        return self._process_rows(reader)
    
    def import_from_excel(self, file_content):
        try:
            from openpyxl import load_workbook
        except ImportError:
            raise ImportError('请安装openpyxl库以支持Excel导入')
        
        workbook = load_workbook(io.BytesIO(file_content), read_only=True)
        worksheet = workbook.active
        
        headers = []
        rows = []
        
        for row_idx, row in enumerate(worksheet.iter_rows(values_only=True)):
            if row_idx == 0:
                headers = [str(cell).strip() if cell else '' for cell in row]
            else:
                row_dict = {}
                for col_idx, cell in enumerate(row):
                    if col_idx < len(headers):
                        header = headers[col_idx]
                        if header:
                            if isinstance(cell, datetime):
                                row_dict[header] = cell.date()
                            else:
                                row_dict[header] = str(cell).strip() if cell is not None else ''
                if any(row_dict.values()):
                    rows.append(row_dict)
        
        workbook.close()
        return self._process_rows(rows)
    
    def _process_rows(self, rows):
        self._cache_lookups()
        results = []
        
        for row_idx, row in enumerate(rows, start=2):
            result = self._process_row(row, row_idx)
            if result:
                results.append(result)
        
        return {
            'imported_count': self.imported_count,
            'updated_count': self.updated_count,
            'skipped_count': self.skipped_count,
            'errors': self.errors,
            'warnings': self.warnings,
            'results': results,
        }
    
    def _process_row(self, row, row_num):
        mapped_data = {}
        
        for header, value in row.items():
            header = header.strip()
            if header in self.FIELD_MAPPING:
                field_name = self.FIELD_MAPPING[header]
                if value is not None:
                    mapped_data[field_name] = str(value).strip()
            elif header:
                mapped_data[header] = str(value).strip() if value else ''
        
        if not mapped_data.get('name'):
            self.errors.append(f'第 {row_num} 行: 缺少客户名称，跳过')
            self.skipped_count += 1
            return None
        
        try:
            with transaction.atomic():
                lead_data = {}
                
                for field in ['name', 'contact_person', 'phone', 'mobile', 
                             'email', 'address', 'description', 'remarks']:
                    if field in mapped_data:
                        lead_data[field] = mapped_data[field]
                
                if 'source' in mapped_data and mapped_data['source']:
                    source_name = mapped_data['source']
                    source = self.cache['sources'].get(source_name)
                    if source:
                        lead_data['source'] = source
                    else:
                        self.warnings.append(f'第 {row_num} 行: 未找到来源 "{source_name}"，使用默认值')
                
                if 'industry' in mapped_data and mapped_data['industry']:
                    industry_name = mapped_data['industry']
                    industry = self.cache['industries'].get(industry_name)
                    if industry:
                        lead_data['industry'] = industry
                    else:
                        self.warnings.append(f'第 {row_num} 行: 未找到行业 "{industry_name}"')
                
                if 'sales_region' in mapped_data and mapped_data['sales_region']:
                    region_name = mapped_data['sales_region']
                    region = self.cache['regions'].get(region_name)
                    if region:
                        lead_data['sales_region'] = region
                
                if 'assigned_to' in mapped_data and mapped_data['assigned_to']:
                    user_name = mapped_data['assigned_to']
                    user = self.cache['users'].get(user_name)
                    if user:
                        lead_data['assigned_to'] = user
                
                if 'status' in mapped_data and mapped_data['status']:
                    status_str = mapped_data['status']
                    status = self.STATUS_MAPPING.get(status_str, 'new')
                    lead_data['status'] = status
                
                if 'priority' in mapped_data and mapped_data['priority']:
                    priority_str = mapped_data['priority']
                    priority = self.PRIORITY_MAPPING.get(priority_str, 'medium')
                    lead_data['priority'] = priority
                
                if 'estimated_budget' in mapped_data and mapped_data['estimated_budget']:
                    try:
                        budget_str = str(mapped_data['estimated_budget']).replace(',', '').strip()
                        if budget_str:
                            lead_data['estimated_budget'] = float(budget_str)
                    except (ValueError, TypeError):
                        self.warnings.append(f'第 {row_num} 行: 预估预算格式错误 "{mapped_data["estimated_budget"]}"')
                
                existing_lead = None
                if mapped_data.get('phone') or mapped_data.get('mobile'):
                    phone = mapped_data.get('phone') or ''
                    mobile = mapped_data.get('mobile') or ''
                    
                    combined_filter = Q()
                    if phone:
                        combined_filter |= Q(phone=phone)
                    if mobile:
                        combined_filter |= Q(mobile=mobile)
                    
                    if combined_filter:
                        existing_lead = Lead.objects.filter(
                            name=lead_data['name']
                        ).filter(combined_filter).first()
                
                if existing_lead:
                    for key, value in lead_data.items():
                        setattr(existing_lead, key, value)
                    
                    if self.request:
                        existing_lead.created_by = existing_lead.created_by or self.request.user
                    
                    existing_lead.save()
                    self.updated_count += 1
                    action = 'updated'
                else:
                    lead = Lead(**lead_data)
                    if self.request:
                        lead.created_by = self.request.user
                        if self.request.user.sales_region and 'sales_region' not in lead_data:
                            lead.sales_region = self.request.user.sales_region
                    
                    lead.save()
                    existing_lead = lead
                    self.imported_count += 1
                    action = 'created'
                
                return {
                    'row': row_num,
                    'action': action,
                    'lead_id': existing_lead.id,
                    'lead_name': existing_lead.name,
                }
                
        except Exception as e:
            self.errors.append(f'第 {row_num} 行: 导入失败 - {str(e)}')
            self.skipped_count += 1
            return None
    
    @staticmethod
    def get_import_template():
        return [
            '客户名称',
            '联系人',
            '电话',
            '手机号',
            '邮箱',
            '地址',
            '来源',
            '行业',
            '区域',
            '分配给',
            '状态',
            '优先级',
            '预估预算',
            '需求描述',
            '备注',
        ]
    
    @staticmethod
    def generate_template_excel():
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
        except ImportError:
            return None
        
        wb = Workbook()
        ws = wb.active
        ws.title = '线索导入模板'
        
        headers = LeadImporter.get_import_template()
        
        header_font = Font(bold=True, size=12, color='FFFFFF')
        header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
        center_alignment = Alignment(horizontal='center', vertical='center')
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center_alignment
            cell.border = thin_border
            ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = 18
        
        example_row = [
            '示例科技有限公司',
            '张三',
            '010-12345678',
            '13800138000',
            'zhangsan@example.com',
            '北京市朝阳区',
            '网络推广',
            '信息技术',
            '华北区',
            'sales01',
            '新线索',
            '中',
            '100000',
            '对CRM系统有需求，需要演示',
            '重要客户',
        ]
        
        for col_idx, value in enumerate(example_row, 1):
            cell = ws.cell(row=2, column=col_idx, value=value)
            cell.alignment = Alignment(horizontal='left', vertical='center')
            cell.border = thin_border
        
        return wb
