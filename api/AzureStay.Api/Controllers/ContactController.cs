using System.Net.Mail;
using AzureStay.Api.Data;
using AzureStay.Api.Models;
using AzureStay.Api.Models.Dtos;
using AzureStay.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace AzureStay.Api.Controllers;

[ApiController]
[Route("api/contact")]
[AllowAnonymous]
public class ContactController : ControllerBase
{
    private readonly AppDbContext _db;
    private readonly IEmailSender _emailSender;
    private readonly ILogger<ContactController> _logger;

    public ContactController(AppDbContext db, IEmailSender emailSender, ILogger<ContactController> logger)
    {
        _db = db;
        _emailSender = emailSender;
        _logger = logger;
    }

    // POST /api/contact — gửi tin nhắn liên hệ công khai (ẩn danh), lưu trạng thái New.
    [HttpPost]
    public async Task<IActionResult> Submit([FromBody] ContactCreateRequest request, CancellationToken ct)
    {
        var fullName = request.FullName?.Trim() ?? string.Empty;
        var email = request.Email?.Trim().ToLowerInvariant() ?? string.Empty;
        var phone = string.IsNullOrWhiteSpace(request.Phone) ? null : request.Phone.Trim();
        var subject = string.IsNullOrWhiteSpace(request.Subject) ? null : request.Subject.Trim();
        var message = request.Message?.Trim() ?? string.Empty;

        var errors = new List<string>();
        if (fullName.Length < 2 || fullName.Length > 120)
            errors.Add("Họ tên phải từ 2 đến 120 ký tự.");
        if (string.IsNullOrWhiteSpace(email) || email.Length > 160 || !MailAddress.TryCreate(email, out _))
            errors.Add("Email không hợp lệ.");
        if (phone is not null && phone.Length > 20)
            errors.Add("Số điện thoại không được vượt quá 20 ký tự.");
        if (subject is not null && subject.Length > 150)
            errors.Add("Chủ đề không được vượt quá 150 ký tự.");
        if (message.Length < 10 || message.Length > 2000)
            errors.Add("Nội dung tin nhắn phải từ 10 đến 2000 ký tự.");

        if (errors.Count > 0)
            return BadRequest(new { message = errors[0], errors });

        var now = DateTime.UtcNow;
        var entity = new ContactMessage
        {
            FullName = fullName,
            Email = email,
            Phone = phone,
            Subject = subject,
            Message = message,
            Status = ContactMessageStatuses.New,
            CreatedAt = now,
            UpdatedAt = now
        };

        _db.ContactMessages.Add(entity);
        await _db.SaveChangesAsync(ct);

        // Thông báo qua email nếu SMTP được bật; lỗi gửi mail không làm hỏng request.
        try
        {
            var mailSubject = $"AzureStay — Tin nhắn liên hệ mới từ {fullName}";
            var mailBody =
                $"Họ tên: {fullName}\n" +
                $"Email: {email}\n" +
                $"Điện thoại: {phone ?? "(không cung cấp)"}\n" +
                $"Chủ đề: {subject ?? "(không có)"}\n\n" +
                $"Nội dung:\n{message}";
            await _emailSender.SendContactNotificationAsync(mailSubject, mailBody, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Lỗi khi gửi email thông báo tin liên hệ #{Id}", entity.Id);
        }

        return StatusCode(StatusCodes.Status201Created, new
        {
            message = "Cảm ơn bạn đã liên hệ. Chúng tôi sẽ phản hồi sớm nhất."
        });
    }
}
