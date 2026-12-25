using System.ComponentModel.DataAnnotations;

namespace AzureStay.Api.Models.Dtos;

public class ContactCreateRequest
{
    [Required(ErrorMessage = "Vui lòng nhập họ tên.")]
    [MinLength(2, ErrorMessage = "Họ tên phải từ 2 đến 120 ký tự.")]
    [MaxLength(120, ErrorMessage = "Họ tên phải từ 2 đến 120 ký tự.")]
    public string? FullName { get; set; }

    [Required(ErrorMessage = "Vui lòng nhập email.")]
    [EmailAddress(ErrorMessage = "Email không hợp lệ.")]
    [MaxLength(160, ErrorMessage = "Email không được vượt quá 160 ký tự.")]
    public string? Email { get; set; }

    [MaxLength(20, ErrorMessage = "Số điện thoại không được vượt quá 20 ký tự.")]
    public string? Phone { get; set; }

    [MaxLength(150, ErrorMessage = "Chủ đề không được vượt quá 150 ký tự.")]
    public string? Subject { get; set; }

    [Required(ErrorMessage = "Vui lòng nhập nội dung tin nhắn.")]
    [MinLength(10, ErrorMessage = "Nội dung tin nhắn phải từ 10 đến 2000 ký tự.")]
    [MaxLength(2000, ErrorMessage = "Nội dung tin nhắn phải từ 10 đến 2000 ký tự.")]
    public string? Message { get; set; }
}

public record ContactMessageDto(
    int Id,
    string FullName,
    string Email,
    string? Phone,
    string? Subject,
    string Message,
    string Status,
    DateTime CreatedAt);

public class ContactMessageStatusRequest
{
    [Required(ErrorMessage = "Vui lòng chọn trạng thái tin nhắn.")]
    [MaxLength(20, ErrorMessage = "Trạng thái tin nhắn không hợp lệ.")]
    public string? Status { get; set; }
}
