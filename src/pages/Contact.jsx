import { useState } from 'react';
import { contactApi, getApiErrorMessage } from '../services/api';
import { isValidEmail } from '../utils/validate';

export default function Contact() {
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [successMsg, setSuccessMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  async function handleSubmit(e) {
    e.preventDefault();
    setSuccessMsg('');
    setErrorMsg('');

    const cleanName = fullName.trim();
    const cleanEmail = email.trim();
    const cleanPhone = phone.trim();
    const cleanSubject = subject.trim();
    const cleanMessage = message.trim();

    if (cleanName.length < 2) {
      setErrorMsg('Vui lòng nhập họ và tên (ít nhất 2 ký tự).');
      return;
    }
    if (!isValidEmail(cleanEmail)) {
      setErrorMsg('Vui lòng nhập địa chỉ email hợp lệ.');
      return;
    }
    if (cleanMessage.length < 10) {
      setErrorMsg('Nội dung tin nhắn phải có ít nhất 10 ký tự.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await contactApi.create({
        fullName: cleanName,
        email: cleanEmail,
        phone: cleanPhone || null,
        subject: cleanSubject || null,
        message: cleanMessage,
      });
      setSuccessMsg(
        res?.message ||
          'Cảm ơn bạn đã liên hệ! Bộ phận hỗ trợ sẽ phản hồi qua email trong thời gian sớm nhất.',
      );
      setFullName('');
      setEmail('');
      setPhone('');
      setSubject('');
      setMessage('');
    } catch (err) {
      setErrorMsg(getApiErrorMessage(err, 'Không thể gửi tin nhắn liên hệ. Vui lòng thử lại.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div>
      <section className="page-banner">
        <div className="container">
          <h1>Liên hệ AzureStay</h1>
          <p>Đội ngũ hỗ trợ khách hàng luôn sẵn sàng giải đáp mọi thắc mắc về đặt phòng.</p>
        </div>
      </section>

      <div className="container static-page">
        <div className="contact-grid">
          <div className="detail-section-card">
            <h2>Thông tin liên hệ</h2>
            <dl className="info-dl" style={{ marginTop: 14 }}>
              <dt>Văn phòng</dt>
              <dd>97 Man Thiện, Phường Hiệp Phú, TP. Thủ Đức, TP. Hồ Chí Minh</dd>
              <dt>Hotline 24/7</dt>
              <dd>1900 6868</dd>
              <dt>Email hỗ trợ</dt>
              <dd>support@azurestay.vn</dd>
              <dt>Giờ làm việc</dt>
              <dd>Thứ 2 – Chủ nhật (07:00 – 22:00)</dd>
            </dl>
          </div>

          <form
            className="detail-section-card"
            onSubmit={handleSubmit}
            noValidate
            style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
          >
            <h2 style={{ marginBottom: 0 }}>Gửi tin nhắn cho chúng tôi</h2>

            {successMsg && <div className="alert alert-success">{successMsg}</div>}
            {errorMsg && <div className="alert alert-error">{errorMsg}</div>}

            <div className="form-field">
              <label className="form-label" htmlFor="contact-name">
                Họ và tên *
              </label>
              <input
                id="contact-name"
                type="text"
                className="form-input"
                maxLength={120}
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Nguyễn Văn A"
              />
            </div>

            <div className="form-grid-2">
              <div className="form-field">
                <label className="form-label" htmlFor="contact-email">
                  Email *
                </label>
                <input
                  id="contact-email"
                  type="email"
                  className="form-input"
                  maxLength={160}
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="email@example.com"
                />
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="contact-phone">
                  Số điện thoại (tuỳ chọn)
                </label>
                <input
                  id="contact-phone"
                  type="tel"
                  className="form-input"
                  maxLength={20}
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="0901234567"
                />
              </div>
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="contact-subject">
                Tiêu đề (tuỳ chọn)
              </label>
              <input
                id="contact-subject"
                type="text"
                className="form-input"
                maxLength={150}
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="Hỏi về đơn đặt phòng, hợp tác đối tác..."
              />
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="contact-message">
                Nội dung * (tối thiểu 10 ký tự)
              </label>
              <textarea
                id="contact-message"
                rows={4}
                className="form-textarea"
                maxLength={2000}
                required
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Mã đơn đặt phòng hoặc câu hỏi của bạn..."
              />
            </div>

            <div>
              <button type="submit" className="btn btn-primary" disabled={submitting}>
                {submitting ? 'Đang gửi...' : 'Gửi yêu cầu hỗ trợ'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
