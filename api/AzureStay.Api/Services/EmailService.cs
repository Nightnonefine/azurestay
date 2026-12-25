using System.Net;
using System.Net.Mail;

namespace AzureStay.Api.Services;

public interface IEmailSender
{
    Task SendAsync(string toEmail, string subject, string plainTextBody, CancellationToken ct = default);
    Task SendContactNotificationAsync(string subject, string plainTextBody, CancellationToken ct = default);
}

// Gửi email SMTP không chặn luồng chính; tắt mặc định ở dev (Email:Enabled = false).
public class EmailService : IEmailSender
{
    private readonly IConfiguration _config;
    private readonly ILogger<EmailService> _logger;

    public EmailService(IConfiguration config, ILogger<EmailService> logger)
    {
        _config = config;
        _logger = logger;
    }

    public async Task SendAsync(string toEmail, string subject, string plainTextBody, CancellationToken ct = default)
    {
        var enabled = _config.GetValue<bool>("Email:Enabled");
        if (!enabled)
        {
            _logger.LogInformation("Email bị tắt (Email:Enabled=false). Bỏ qua email tới {To}: {Subject}", toEmail, subject);
            return;
        }

        var host = _config["Email:Host"];
        var from = _config["Email:From"];
        var port = _config.GetValue<int?>("Email:Port") ?? 587;
        var user = _config["Email:User"];
        var password = _config["Email:Password"];

        if (string.IsNullOrWhiteSpace(host) || string.IsNullOrWhiteSpace(from) || string.IsNullOrWhiteSpace(toEmail))
        {
            _logger.LogWarning("Thiếu cấu hình SMTP (Host/From/To). Bỏ qua email: {Subject}", subject);
            return;
        }

        try
        {
            using var message = new MailMessage
            {
                From = new MailAddress(from),
                Subject = subject,
                Body = plainTextBody,
                IsBodyHtml = false
            };
            message.To.Add(toEmail.Trim());

            using var client = new SmtpClient(host, port)
            {
                EnableSsl = true
            };

            if (!string.IsNullOrWhiteSpace(user))
                client.Credentials = new NetworkCredential(user, password ?? string.Empty);

            await client.SendMailAsync(message, ct);
            _logger.LogInformation("Đã gửi email tới {To}: {Subject}", toEmail, subject);
        }
        catch (Exception ex)
        {
            // Lỗi SMTP không được làm hỏng nghiệp vụ đặt phòng hay gửi liên hệ.
            _logger.LogError(ex, "Không thể gửi email tới {To}: {Subject}", toEmail, subject);
        }
    }

    public Task SendContactNotificationAsync(string subject, string plainTextBody, CancellationToken ct = default)
    {
        var to = _config["Email:To"];
        if (string.IsNullOrWhiteSpace(to))
        {
            _logger.LogInformation("Chưa cấu hình Email:To. Bỏ qua thông báo tin liên hệ: {Subject}", subject);
            return Task.CompletedTask;
        }

        return SendAsync(to, subject, plainTextBody, ct);
    }
}
