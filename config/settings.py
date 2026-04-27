DATABASE_URL = 'sqlite:///crm_system.db'

EMAIL_CONFIG = {
    'smtp_server': 'smtp.example.com',
    'smtp_port': 587,
    'sender_email': 'crm@example.com',
    'sender_password': 'password',
}

POSITION_LEVELS = {
    'STAFF': 1,
    'SENIOR_STAFF': 2,
    'MANAGER': 3,
    'DIRECTOR': 4,
    'VP': 5,
}

MEETING_ROOM_TYPES = {
    'SMALL_MEETING': {
        'name': '小型接待室',
        'capacity': 6,
        'min_level': POSITION_LEVELS['STAFF'],
    },
    'MEETING': {
        'name': '客户接待室',
        'capacity': 12,
        'min_level': POSITION_LEVELS['SENIOR_STAFF'],
    },
    'DEMO': {
        'name': '产品演示室',
        'capacity': 20,
        'min_level': POSITION_LEVELS['MANAGER'],
    },
    'VIP_DEMO': {
        'name': 'VIP演示室',
        'capacity': 30,
        'min_level': POSITION_LEVELS['DIRECTOR'],
    },
}

LEAD_STATUSES = {
    'NEW': '新线索',
    'CONTACTED': '已联系',
    'FOLLOWING': '跟进中',
    'QUALIFIED': '有效线索',
    'CONVERTED': '已转化',
    'LOST': '已流失',
}

CUSTOMER_STATUSES = {
    'POTENTIAL': '潜在客户',
    'INTENTION': '意向客户',
    'NEGOTIATION': '洽谈中',
    'SIGNED': '已签约',
    'LOST': '已流失',
}

CONTRACT_STATUSES = {
    'DRAFT': '草稿',
    'SUBMITTED': '已提交',
    'DUPLICATE_CHECKED': '查重通过',
    'PENDING_REVIEW': '待审核',
    'APPROVED': '已通过',
    'REJECTED': '已拒绝',
    'SIGNED': '已签署',
    'EXPIRED': '已过期',
}

MEETING_STATUSES = {
    'PENDING': '待确认',
    'CONFIRMED': '已确认',
    'CHECKED_IN': '已签到',
    'COMPLETED': '已完成',
    'CANCELLED': '已取消',
}

BUDGET_STATUSES = {
    'ALLOCATED': '已分配',
    'FROZEN': '已冻结',
    'EXHAUSTED': '已用尽',
}

EXPENSE_STATUSES = {
    'SUBMITTED': '已提交',
    'PENDING_APPROVAL': '待审批',
    'APPROVED': '已通过',
    'REJECTED': '已拒绝',
    'PAID': '已付款',
}

TASK_STATUSES = {
    'PENDING': '待处理',
    'IN_PROGRESS': '进行中',
    'COMPLETED': '已完成',
    'OVERDUE': '已逾期',
}
