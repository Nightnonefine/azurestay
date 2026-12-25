import { Link } from 'react-router-dom';

export default function About() {
  return (
    <div>
      <section className="page-banner">
        <div className="container">
          <h1>Về AzureStay</h1>
          <p>Nền tảng đặt phòng khách sạn trực tuyến minh bạch, nhanh chóng và đáng tin cậy.</p>
        </div>
      </section>

      <div className="container static-page">
        <div className="detail-section-card">
          <h2>Sứ mệnh của chúng tôi</h2>
          <p style={{ marginTop: 8 }}>
            AzureStay kết nối du khách với các khách sạn và khu nghỉ dưỡng chất lượng tại Đà Nẵng,
            Hà Nội, TP.HCM, Đà Lạt, Nha Trang và Phú Quốc. Mọi thông tin loại phòng, sức chứa, tiện
            ích và số phòng trống đều được đồng bộ trực tiếp từ hệ thống quản lý của đối tác lưu trú.
          </p>
        </div>

        <div className="features-grid">
          <article className="feature-card">
            <div className="feature-icon">✓</div>
            <h3>Tồn kho chính xác</h3>
            <p>
              Số phòng trống được tính theo từng ngày dựa trên lượng đơn hiện có, đảm bảo giữ phòng
              ngay khi bạn hoàn tất đặt chỗ.
            </p>
          </article>
          <article className="feature-card">
            <div className="feature-icon">₫</div>
            <h3>Giá cả minh bạch</h3>
            <p>
              Đơn giá mỗi đêm được hiển thị rõ ràng theo từng hạng phòng, không phát sinh chi phí ẩn
              khi nhận phòng.
            </p>
          </article>
          <article className="feature-card">
            <div className="feature-icon">★</div>
            <h3>Đánh giá thực tế</h3>
            <p>
              Chỉ những khách hàng đã hoàn tất lưu trú mới có thể gửi nhận xét, giúp bạn tham khảo
              khách quan trước khi chọn phòng.
            </p>
          </article>
        </div>

        <section className="team-section" aria-labelledby="team-heading">
          <div className="section-head">
            <div>
              <h2 id="team-heading">Đội ngũ của chúng tôi</h2>
              <p>Các bộ phận phối hợp vận hành AzureStay mỗi ngày.</p>
            </div>
          </div>

          <div className="team-grid">
            <article className="feature-card team-card">
              <div className="team-avatar" aria-hidden="true">BĐ</div>
              <h3>Ban điều hành &amp; phát triển sản phẩm</h3>
              <p className="team-role">Chiến lược &amp; trải nghiệm người dùng</p>
              <p>
                Định hướng chất lượng dịch vụ, tối ưu quy trình tìm kiếm và đặt phòng rõ ràng,
                dễ sử dụng cho cả du khách lẫn đối tác.
              </p>
            </article>

            <article className="feature-card team-card">
              <div className="team-avatar teal" aria-hidden="true">KT</div>
              <h3>Đội ngũ kỹ thuật</h3>
              <p className="team-role">Hệ thống, bảo mật &amp; tồn kho thời gian thực</p>
              <p>
                Xây dựng và duy trì nền tảng web, cơ chế kiểm tra phòng trống chính xác cùng
                hạ tầng bảo vệ tài khoản người dùng.
              </p>
            </article>

            <article className="feature-card team-card">
              <div className="team-avatar gold" aria-hidden="true">CS</div>
              <h3>Bộ phận chăm sóc khách hàng</h3>
              <p className="team-role">Hỗ trợ đặt phòng &amp; giải đáp thắc mắc</p>
              <p>
                Tiếp nhận yêu cầu từ trang Liên hệ, hỗ trợ thay đổi lịch trình và xử lý kịp thời
                các tình huống phát sinh trong kỳ lưu trú.
              </p>
            </article>

            <article className="feature-card team-card">
              <div className="team-avatar navy-soft" aria-hidden="true">ĐT</div>
              <h3>Quan hệ đối tác khách sạn</h3>
              <p className="team-role">Kiểm duyệt &amp; đồng hành cùng chủ lưu trú</p>
              <p>
                Phối hợp với các khách sạn, khu nghỉ dưỡng để cập nhật giá, hình ảnh và chính sách
                phòng minh bạch trên hệ thống.
              </p>
            </article>
          </div>
        </section>

        <div>
          <Link to="/hotels" className="btn btn-primary">
            Khám phá danh sách khách sạn
          </Link>
        </div>
      </div>
    </div>
  );
}
