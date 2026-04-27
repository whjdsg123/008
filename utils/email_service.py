import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from config import EMAIL_CONFIG


class EmailService:
    def __init__(self):
        self.smtp_server = EMAIL_CONFIG['smtp_server']
        self.smtp_port = EMAIL_CONFIG['smtp_port']
        self.sender_email = EMAIL_CONFIG['sender_email']
        self.sender_password = EMAIL_CONFIG['sender_password']

    def send_email(self, to_email, subject, body, is_html=False):
        message = MIMEMultipart()
        message['From'] = self.sender_email
        message['To'] = to_email
        message['Subject'] = subject

        if is_html:
            message.attach(MIMEText(body, 'html'))
        else:
            message.attach(MIMEText(body, 'plain'))

        try:
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.sendmail(self.sender_email, to_email, message.as_string())
            return True
        except Exception as e:
            print(f"邮件发送失败: {e}")
            return False

    def send_birthday_notification(self, customer):
        subject = f"亲爱的 {customer.name}，生日快乐！"
        body = f"""
        <html>
        <body>
            <h2>生日快乐！</h2>
            <p>亲爱的 {customer.name}：</p>
            <p>在这个特别的日子里，我们衷心地祝您生日快乐！</p>
            <p>感谢您一直以来对我们的支持与信任。</p>
            <p>如有任何需求，请随时联系我们。</p>
            <br>
            <p>此致</p>
            <p>客户关系管理系统</p>
        </body>
        </html>
        """
        if customer.email:
            return self.send_email(customer.email, subject, body, is_html=True)
        return False

    def send_contract_expiry_notification(self, contract, days_before=7):
        subject = f"合同即将到期提醒 - {contract.contract_no}"
        body = f"""
        <html>
        <body>
            <h2>合同即将到期提醒</h2>
            <p>尊敬的 {contract.customer.name}：</p>
            <p>您的合同 <strong>{contract.contract_no}</strong> 将于 {days_before} 天后到期。</p>
            <p>合同详情：</p>
            <ul>
                <li>合同编号：{contract.contract_no}</li>
                <li>合同金额：¥{contract.amount:,}</li>
                <li>到期日期：{contract.end_date}</li>
            </ul>
            <p>如需续签或有任何疑问，请及时联系您的专属销售顾问。</p>
            <br>
            <p>此致</p>
            <p>客户关系管理系统</p>
        </body>
        </html>
        """
        if contract.customer.email:
            return self.send_email(contract.customer.email, subject, body, is_html=True)
        return False

    def send_task_reminder(self, task):
        subject = f"待办任务提醒 - {task.title}"
        body = f"""
        <html>
        <body>
            <h2>待办任务提醒</h2>
            <p>您有一个待办任务需要处理：</p>
            <ul>
                <li>任务标题：{task.title}</li>
                <li>任务描述：{task.description}</li>
                <li>截止日期：{task.due_date}</li>
                <li>优先级：{task.priority}</li>
            </ul>
            <p>请及时完成此任务。</p>
            <br>
            <p>此致</p>
            <p>客户关系管理系统</p>
        </body>
        </html>
        """
        if task.assignee_email:
            return self.send_email(task.assignee_email, subject, body, is_html=True)
        return False
