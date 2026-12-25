using System.ComponentModel.DataAnnotations;

namespace AzureStay.Api.Models;

// Tin nhắn gửi từ trang Liên hệ công khai để Admin xử lý.
public class ContactMessage
{
    public int Id { get; set; }

    [MaxLength(120)]
    public string FullName { get; set; } = string.Empty;

    [MaxLength(160)]
    public string Email { get; set; } = string.Empty;

    [MaxLength(20)]
    public string? Phone { get; set; }

    [MaxLength(150)]
    public string? Subject { get; set; }

    [MaxLength(2000)]
    public string Message { get; set; } = string.Empty;

    [MaxLength(20)]
    public string Status { get; set; } = ContactMessageStatuses.New;

    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}
