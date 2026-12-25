import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import PortalNav from '../../components/PortalNav';
import Spinner from '../../components/Spinner';
import { adminApi, getApiErrorMessage, metaApi } from '../../services/api';
import '../../styles/owner.css';
import '../../styles/admin.css';
import { validateHotel } from '../../utils/validate';

const INITIAL_FORM = {
  name: '',
  city: '',
  district: '',
  address: '',
  description: '',
  starRating: 4,
  amenities: [],
  ownerId: '',
  featured: false,
};

export default function AdminHotelForm() {
  const { id } = useParams();
  const hotelId = Number(id);
  const isEdit = Boolean(id);
  const navigate = useNavigate();

  const [form, setForm] = useState(INITIAL_FORM);
  const [cities, setCities] = useState([]);
  const [amenitiesMeta, setAmenitiesMeta] = useState([]);
  const [owners, setOwners] = useState([]);
  const [loading, setLoading] = useState(true);
  const [notFoundError, setNotFoundError] = useState('');
  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setServerError('');
    setNotFoundError('');

    Promise.all([
      metaApi.cities().catch(() => []),
      metaApi.amenities().catch(() => []),
      adminApi.users({ role: 'Owner', pageSize: 50 }),
      isEdit ? adminApi.hotel(hotelId).catch(() => null) : Promise.resolve(null),
    ])
      .then(async ([cityList, amenityList, ownerRes, targetHotel]) => {
        if (!active) return;
        const cityNames = Array.isArray(cityList) ? cityList.map((c) => c.city) : [];
        const ownerItems = Array.isArray(ownerRes?.items) ? ownerRes.items : [];

        setAmenitiesMeta(Array.isArray(amenityList) ? amenityList : []);
        setOwners(ownerItems);

        if (isEdit) {
          if (!targetHotel) {
            setNotFoundError('Không tìm thấy khách sạn cần chỉnh sửa.');
            setCities(cityNames);
            return;
          }

          if (targetHotel.city && !cityNames.includes(targetHotel.city)) {
            cityNames.push(targetHotel.city);
          }

          const description = targetHotel.description || '';
          const amenities = Array.isArray(targetHotel.amenities) ? targetHotel.amenities : [];

          setForm({
            name: targetHotel.name || '',
            city: targetHotel.city || '',
            district: targetHotel.district || '',
            address: targetHotel.address || '',
            description,
            starRating: targetHotel.starRating || 4,
            amenities,
            ownerId: targetHotel.ownerId ? String(targetHotel.ownerId) : '',
            featured: Boolean(targetHotel.featured),
          });
        } else if (ownerItems.length > 0) {
          setForm((prev) => ({
            ...prev,
            ownerId: prev.ownerId || String(ownerItems[0].id),
          }));
        }

        setCities(cityNames);
      })
      .catch((err) => {
        if (!active) return;
        setServerError(getApiErrorMessage(err, 'Không tải được dữ liệu biểu mẫu khách sạn.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [hotelId, isEdit]);

  function toggleAmenity(code) {
    setForm((prev) => {
      const exists = prev.amenities.includes(code);
      return {
        ...prev,
        amenities: exists
          ? prev.amenities.filter((item) => item !== code)
          : [...prev.amenities, code],
      };
    });
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setServerError('');

    const validationErrors = validateHotel(form);
    if (!form.ownerId || !Number.isInteger(Number(form.ownerId)) || Number(form.ownerId) < 1) {
      validationErrors.ownerId = 'Vui lòng chọn chủ khách sạn.';
    }
    setErrors(validationErrors);
    if (Object.keys(validationErrors).length > 0) return;

    const payload = {
      name: form.name.trim(),
      city: form.city.trim(),
      district: form.district.trim(),
      address: form.address.trim(),
      description: form.description.trim(),
      starRating: Number(form.starRating),
      amenities: form.amenities.join(','),
      ownerId: Number(form.ownerId),
      featured: Boolean(form.featured),
    };

    setSubmitting(true);
    try {
      if (isEdit) {
        await adminApi.updateHotel(hotelId, payload);
      } else {
        await adminApi.createHotel(payload);
      }
      navigate('/admin/hotels', { replace: true });
    } catch (err) {
      setServerError(getApiErrorMessage(err, 'Không thể lưu thông tin khách sạn.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="container portal-page">
      <div className="portal-header">
        <div>
          <h1>{isEdit ? 'Sửa khách sạn' : 'Thêm khách sạn mới'}</h1>
          <p className="portal-subtitle">
            {isEdit
              ? 'Cập nhật thông tin khách sạn, chủ sở hữu và nhãn nổi bật (trạng thái duyệt giữ nguyên).'
              : 'Khách sạn do quản trị viên tạo sẽ được kích hoạt (Đang hoạt động) ngay.'}
          </p>
        </div>
        <div className="portal-header-actions">
          <Link to="/admin/hotels" className="btn btn-outline btn-sm">
            ← Quay lại danh sách
          </Link>
        </div>
      </div>

      <PortalNav area="admin" />

      {loading ? (
        <Spinner text="Đang tải dữ liệu khách sạn..." />
      ) : notFoundError ? (
        <div className="alert alert-error">
          <p>{notFoundError}</p>
          <Link to="/admin/hotels" className="btn btn-outline btn-sm" style={{ marginTop: 10 }}>
            Về danh sách khách sạn
          </Link>
        </div>
      ) : (
        <div className="portal-card">
          {serverError && <div className="alert alert-error">{serverError}</div>}

          <form onSubmit={handleSubmit} noValidate>
            <div className="portal-form-grid">
              <div className="form-field portal-form-full">
                <label className="form-label" htmlFor="admin-hotel-name">
                  Tên khách sạn *
                </label>
                <input
                  id="admin-hotel-name"
                  type="text"
                  className={`form-input${errors.name ? ' is-invalid' : ''}`}
                  placeholder="Ví dụ: Azure Bay Resort Đà Nẵng"
                  value={form.name}
                  onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
                />
                {errors.name && <span className="form-error">{errors.name}</span>}
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="admin-hotel-owner">
                  Chủ khách sạn *
                </label>
                <select
                  id="admin-hotel-owner"
                  className={`form-select${errors.ownerId ? ' is-invalid' : ''}`}
                  value={form.ownerId}
                  onChange={(e) => setForm((p) => ({ ...p, ownerId: e.target.value }))}
                >
                  <option value="">-- Chọn chủ khách sạn --</option>
                  {owners.map((owner) => (
                    <option key={owner.id} value={owner.id}>
                      {owner.email} — {owner.fullName}
                    </option>
                  ))}
                </select>
                {errors.ownerId && <span className="form-error">{errors.ownerId}</span>}
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="admin-hotel-stars">
                  Hạng sao (1 - 5) *
                </label>
                <select
                  id="admin-hotel-stars"
                  className={`form-select${errors.starRating ? ' is-invalid' : ''}`}
                  value={form.starRating}
                  onChange={(e) => setForm((p) => ({ ...p, starRating: Number(e.target.value) }))}
                >
                  {[5, 4, 3, 2, 1].map((s) => (
                    <option key={s} value={s}>
                      {s} sao ({'★'.repeat(s)})
                    </option>
                  ))}
                </select>
                {errors.starRating && <span className="form-error">{errors.starRating}</span>}
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="admin-hotel-city">
                  Thành phố *
                </label>
                <input
                  id="admin-hotel-city"
                  type="text"
                  list="admin-city-options"
                  className={`form-input${errors.city ? ' is-invalid' : ''}`}
                  placeholder="Ví dụ: Đà Nẵng"
                  value={form.city}
                  onChange={(e) => setForm((p) => ({ ...p, city: e.target.value }))}
                />
                <datalist id="admin-city-options">
                  {cities.map((c) => (
                    <option key={c} value={c} />
                  ))}
                </datalist>
                {errors.city && <span className="form-error">{errors.city}</span>}
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="admin-hotel-district">
                  Quận / Huyện *
                </label>
                <input
                  id="admin-hotel-district"
                  type="text"
                  className={`form-input${errors.district ? ' is-invalid' : ''}`}
                  placeholder="Ví dụ: Sơn Trà"
                  value={form.district}
                  onChange={(e) => setForm((p) => ({ ...p, district: e.target.value }))}
                />
                {errors.district && <span className="form-error">{errors.district}</span>}
              </div>

              <div className="form-field portal-form-full">
                <label className="form-label" htmlFor="admin-hotel-address">
                  Địa chỉ chi tiết *
                </label>
                <input
                  id="admin-hotel-address"
                  type="text"
                  className={`form-input${errors.address ? ' is-invalid' : ''}`}
                  placeholder="Số nhà, tên đường, phường..."
                  value={form.address}
                  onChange={(e) => setForm((p) => ({ ...p, address: e.target.value }))}
                />
                {errors.address && <span className="form-error">{errors.address}</span>}
              </div>

              <div className="form-field portal-form-full">
                <span className="form-label">Tiện ích khách sạn</span>
                <div className="amenities-check-grid">
                  {amenitiesMeta.map((am) => (
                    <label key={am.code} className="check-item">
                      <input
                        type="checkbox"
                        checked={form.amenities.includes(am.code)}
                        onChange={() => toggleAmenity(am.code)}
                      />
                      <span>{am.label}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="form-field portal-form-full">
                <label className="form-label" htmlFor="admin-hotel-desc">
                  Mô tả khách sạn
                </label>
                <textarea
                  id="admin-hotel-desc"
                  rows={5}
                  className={`form-textarea${errors.description ? ' is-invalid' : ''}`}
                  placeholder="Giới thiệu về vị trí, dịch vụ, không gian nghỉ dưỡng..."
                  value={form.description}
                  onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))}
                />
                {errors.description && <span className="form-error">{errors.description}</span>}
              </div>

              <div className="form-field portal-form-full">
                <label className="check-item">
                  <input
                    type="checkbox"
                    checked={form.featured}
                    onChange={(e) => setForm((p) => ({ ...p, featured: e.target.checked }))}
                  />
                  <span>Nổi bật (Featured)</span>
                </label>
              </div>

              <div className="form-actions-row portal-form-full">
                <Link to="/admin/hotels" className="btn btn-outline">
                  Huỷ
                </Link>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  {submitting
                    ? 'Đang lưu...'
                    : isEdit
                      ? 'Lưu thay đổi'
                      : 'Tạo khách sạn'}
                </button>
              </div>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
