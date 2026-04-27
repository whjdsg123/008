import qrcode
from io import BytesIO
from datetime import datetime


class QRCodeGenerator:
    @staticmethod
    def generate_meeting_qr(meeting_id, room_id, check_in_code):
        data = {
            'type': 'meeting_check_in',
            'meeting_id': meeting_id,
            'room_id': room_id,
            'check_in_code': check_in_code,
            'generated_at': datetime.now().isoformat()
        }

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(str(data))
        qr.make(fit=True)

        img = qr.make_image(fill_color='black', back_color='white')

        buffer = BytesIO()
        img.save(buffer, format='PNG')
        return buffer.getvalue()

    @staticmethod
    def generate_qr_image_path(meeting_id, room_id, check_in_code, output_path):
        qr_data = QRCodeGenerator.generate_meeting_qr(meeting_id, room_id, check_in_code)
        with open(output_path, 'wb') as f:
            f.write(qr_data)
        return output_path

    @staticmethod
    def generate_check_in_url(meeting_id, check_in_code):
        return f"http://crm.example.com/checkin/{meeting_id}?code={check_in_code}"
