using AzureStay.Api.Data;
using AzureStay.Api.Models;
using AzureStay.Api.Models.Dtos;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace AzureStay.Api.Controllers.Admin;

[ApiController]
[Route("api/admin/contact-messages")]
[Authorize(Roles = UserRoles.Admin)]
public class AdminContactMessagesController : ControllerBase
{
    private static readonly HashSet<string> ValidStatuses = new(StringComparer.OrdinalIgnoreCase)
    {
        ContactMessageStatuses.New,
        ContactMessageStatuses.Read
    };

    private readonly AppDbContext _db;

    public AdminContactMessagesController(AppDbContext db) => _db = db;

    // GET /api/admin/contact-messages — danh sách tin nhắn liên hệ có tìm kiếm, lọc trạng thái, sắp xếp và phân trang.
    [HttpGet]
    public async Task<IActionResult> GetMessages(
        [FromQuery] string? q = null,
        [FromQuery] string? status = null,
        [FromQuery] string? sort = "newest",
        [FromQuery] int page = 1,
        [FromQuery] int pageSize = 10,
        CancellationToken ct = default)
    {
        page = Math.Max(1, page);
        pageSize = Math.Clamp(pageSize, 1, 50);

        var query = _db.ContactMessages.AsNoTracking();

        if (!string.IsNullOrWhiteSpace(status))
        {
            var matchedStatus = ValidStatuses.FirstOrDefault(s => s.Equals(status.Trim(), StringComparison.OrdinalIgnoreCase));
            if (matchedStatus is null)
                return BadRequest(new { message = "Trạng thái lọc tin nhắn chỉ nhận New hoặc Read." });

            query = query.Where(m => m.Status == matchedStatus);
        }

        if (!string.IsNullOrWhiteSpace(q))
        {
            var pattern = $"%{q.Trim()}%";
            query = query.Where(m =>
                EF.Functions.Like(m.FullName, pattern)
                || EF.Functions.Like(m.Email, pattern)
                || (m.Subject != null && EF.Functions.Like(m.Subject, pattern))
                || EF.Functions.Like(m.Message, pattern));
        }

        query = sort?.Trim().ToLowerInvariant() switch
        {
            "oldest" => query.OrderBy(m => m.CreatedAt).ThenBy(m => m.Id),
            _ => query.OrderByDescending(m => m.CreatedAt).ThenByDescending(m => m.Id)
        };

        var total = await query.CountAsync(ct);
        var items = await query
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .Select(m => new ContactMessageDto(
                m.Id,
                m.FullName,
                m.Email,
                m.Phone,
                m.Subject,
                m.Message,
                m.Status,
                m.CreatedAt))
            .ToListAsync(ct);

        return Ok(new PagedResult<ContactMessageDto>(total, page, pageSize, items));
    }

    // PUT /api/admin/contact-messages/{id}/status — đánh dấu tin nhắn New hoặc Read.
    [HttpPut("{id:int}/status")]
    public async Task<IActionResult> UpdateStatus(
        int id,
        [FromBody] ContactMessageStatusRequest request,
        CancellationToken ct)
    {
        var matchedStatus = ValidStatuses.FirstOrDefault(s => s.Equals(request.Status?.Trim(), StringComparison.OrdinalIgnoreCase));
        if (matchedStatus is null)
            return BadRequest(new { message = "Trạng thái tin nhắn chỉ nhận New hoặc Read." });

        var message = await _db.ContactMessages.FirstOrDefaultAsync(m => m.Id == id, ct);
        if (message is null)
            return NotFound(new { message = "Không tìm thấy tin nhắn liên hệ." });

        message.Status = matchedStatus;
        message.UpdatedAt = DateTime.UtcNow;
        await _db.SaveChangesAsync(ct);

        return Ok(new ContactMessageDto(
            message.Id,
            message.FullName,
            message.Email,
            message.Phone,
            message.Subject,
            message.Message,
            message.Status,
            message.CreatedAt));
    }
}
