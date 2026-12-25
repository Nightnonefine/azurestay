import { useState } from 'react';
import EmptyState from '../../components/EmptyState';
import Pagination from '../../components/Pagination';
import PortalNav from '../../components/PortalNav';
import Spinner from '../../components/Spinner';
import StatusBadge from '../../components/StatusBadge';
import { useDebounce } from '../../hooks/useDebounce';
import { useList } from '../../hooks/useList';
import { adminApi, getApiErrorMessage } from '../../services/api';
import '../../styles/owner.css';
import '../../styles/admin.css';
import { formatDateTime } from '../../utils/format';

const PAGE_SIZE = 10;

function truncateMessage(text, max = 80) {
  const s = String(text || '').trim();
  if (s.length <= max) return s;
  return `${s.slice(0, max)}…`;
}

export default function AdminMessages() {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [sort, setSort] = useState('newest');
  const debouncedQ = useDebounce(search, 300);

  const [feedback, setFeedback] = useState({ type: '', text: '' });
  const [updatingId, setUpdatingId] = useState(null);
  const [selectedMessage, setSelectedMessage] = useState(null);

  const { items, total, loading, error, page, setPage, reload } = useList(
    ({ page: p, pageSize }) =>
      adminApi.contactMessages({
        q: debouncedQ,
        status: statusFilter,
        sort,
        page: p,
        pageSize,
      }),
    [debouncedQ, statusFilter, sort],
    { pageSize: PAGE_SIZE },
  );

  async function handleToggleStatus(msg) {
    const nextStatus = msg.status === 'Read' ? 'New' : 'Read';
    setUpdatingId(msg.id);
    setFeedback({ type: '', text: '' });
    try {
      await adminApi.updateContactStatus(msg.id, { status: nextStatus });
      setFeedback({
        type: 'success',
        text:
          nextStatus === 'Read'
            ? `Đã đánh dấu tin nhắn từ ${msg.fullName} là đã đọc.`
            : `Đã đánh dấu tin nhắn từ ${msg.fullName} là chưa đọc.`,
      });
      if (selectedMessage?.id === msg.id) {
        setSelectedMessage((prev) => (prev ? { ...prev, status: nextStatus } : null));
      }
      reload();
    } catch (err) {
      setFeedback({
        type: 'error',
        text: getApiErrorMessage(err, 'Không thể cập nhật trạng thái tin nhắn.'),
      });
    } finally {
      setUpdatingId(null);
    }
  }

  return (
    <div className="container portal-page">
      <div className="portal-header">
        <div>
          <h1>Tin nhắn liên hệ</h1>
          <p className="portal-subtitle">
            Xem và quản lý các yêu cầu hỗ trợ khách hàng gửi từ trang Liên hệ.
          </p>
        </div>
      </div>

      <PortalNav area="admin" />

      <div className="toolbar-grid">
        <div className="form-field">
          <label className="form-label" htmlFor="am-search">
            Tìm kiếm
          </label>
          <input
            id="am-search"
            type="search"
            className="form-input"
            placeholder="Họ tên, email, tiêu đề, nội dung..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>

        <div className="form-field">
          <label className="form-label" htmlFor="am-status">
            Trạng thái
          </label>
          <select
            id="am-status"
            className="form-select"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">Tất cả trạng thái</option>
            <option value="New">Mới</option>
            <option value="Read">Đã đọc</option>
          </select>
        </div>

        <div className="form-field">
          <label className="form-label" htmlFor="am-sort">
            Sắp xếp
          </label>
          <select
            id="am-sort"
            className="form-select"
            value={sort}
            onChange={(e) => {
              setSort(e.target.value);
              setPage(1);
            }}
          >
            <option value="newest">Mới nhất</option>
            <option value="oldest">Cũ nhất</option>
          </select>
        </div>
      </div>

      <div className="toolbar-meta">
        <span>{loading ? 'Đang tải...' : `Tổng ${total} tin nhắn`}</span>
        {(search || statusFilter) && (
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={() => {
              setSearch('');
              setStatusFilter('');
              setSort('newest');
              setPage(1);
            }}
          >
            Xoá bộ lọc
          </button>
        )}
      </div>

      {feedback.text && (
        <div className={`alert ${feedback.type === 'error' ? 'alert-error' : 'alert-success'}`}>
          {feedback.text}
        </div>
      )}

      {loading ? (
        <Spinner text="Đang tải danh sách tin nhắn..." />
      ) : error ? (
        <div className="alert alert-error">
          <p>{error}</p>
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={reload}
            style={{ marginTop: 10 }}
          >
            Thử lại
          </button>
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon="✉"
          title="Không có tin nhắn liên hệ"
          description="Chưa có tin nhắn nào khớp bộ lọc hiện tại."
        />
      ) : (
        <>
          <div className="table-wrap">
            <table className="portal-table">
              <thead>
                <tr>
                  <th>Người gửi</th>
                  <th>Tiêu đề</th>
                  <th>Nội dung</th>
                  <th>Ngày gửi</th>
                  <th>Trạng thái</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {items.map((msg) => (
                  <tr key={msg.id}>
                    <td data-label="Người gửi">
                      <div className="table-title">{msg.fullName}</div>
                      <div className="table-sub">{msg.email}</div>
                      {msg.phone && <div className="table-sub">{msg.phone}</div>}
                    </td>
                    <td data-label="Tiêu đề">{msg.subject || '—'}</td>
                    <td data-label="Nội dung">
                      <div className="message-preview-cell">
                        <span>{truncateMessage(msg.message)}</span>
                        <button
                          type="button"
                          className="message-link-btn"
                          onClick={() => setSelectedMessage(msg)}
                        >
                          Xem đầy đủ
                        </button>
                      </div>
                    </td>
                    <td data-label="Ngày gửi">{formatDateTime(msg.createdAt)}</td>
                    <td data-label="Trạng thái">
                      <StatusBadge status={msg.status} />
                    </td>
                    <td data-label="Thao tác">
                      <div className="table-actions">
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={() => setSelectedMessage(msg)}
                        >
                          Chi tiết
                        </button>
                        <button
                          type="button"
                          className={`btn btn-sm ${msg.status === 'Read' ? 'btn-outline' : 'btn-primary'}`}
                          disabled={updatingId === msg.id}
                          onClick={() => handleToggleStatus(msg)}
                        >
                          {updatingId === msg.id
                            ? 'Đang cập nhật...'
                            : msg.status === 'Read'
                              ? 'Đánh dấu chưa đọc'
                              : 'Đánh dấu đã đọc'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} />
        </>
      )}

      {selectedMessage && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="msg-detail-title"
        >
          <div className="modal-card modal-card-lg">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
              <h3 id="msg-detail-title">Chi tiết tin nhắn liên hệ</h3>
              <StatusBadge status={selectedMessage.status} />
            </div>

            <dl className="hotel-info-dl">
              <dt>Họ tên</dt>
              <dd>{selectedMessage.fullName}</dd>
              <dt>Email</dt>
              <dd>{selectedMessage.email}</dd>
              <dt>Số điện thoại</dt>
              <dd>{selectedMessage.phone || 'Không cung cấp'}</dd>
              <dt>Tiêu đề</dt>
              <dd>{selectedMessage.subject || 'Không có tiêu đề'}</dd>
              <dt>Ngày gửi</dt>
              <dd>{formatDateTime(selectedMessage.createdAt)}</dd>
            </dl>

            <div className="message-full-body">{selectedMessage.message}</div>

            <div className="modal-actions">
              <button
                type="button"
                className="btn btn-outline btn-sm"
                disabled={updatingId === selectedMessage.id}
                onClick={() => handleToggleStatus(selectedMessage)}
              >
                {updatingId === selectedMessage.id
                  ? 'Đang cập nhật...'
                  : selectedMessage.status === 'Read'
                    ? 'Đánh dấu chưa đọc'
                    : 'Đánh dấu đã đọc'}
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => setSelectedMessage(null)}
              >
                Đóng
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
