using AzureStay.Api.Data;
using AzureStay.Api.Models;
using AzureStay.Api.Models.Dtos;
using AzureStay.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace AzureStay.Api.Controllers.Admin;

[ApiController]
[Route("api/admin/hotels")]
[Authorize(Roles = UserRoles.Admin)]
public class AdminHotelsController : ControllerBase
{
    private static readonly HashSet<string> ValidFilterStatuses = new(StringComparer.OrdinalIgnoreCase)
    {
        HotelStatuses.Pending,
        HotelStatuses.Active,
        HotelStatuses.Suspended,
        HotelStatuses.Rejected
    };

    private static readonly HashSet<string> ValidDecisionStatuses = new(StringComparer.OrdinalIgnoreCase)
    {
        HotelStatuses.Active,
        HotelStatuses.Suspended,
        HotelStatuses.Rejected
    };

    private readonly AppDbContext _db;
    private readonly SlugService _slugService;

    public AdminHotelsController(AppDbContext db, SlugService slugService)
    {
        _db = db;
        _slugService = slugService;
    }

    // GET /api/admin/hotels — danh sách mọi khách sạn kèm email chủ sở hữu.
    [HttpGet]
    public async Task<IActionResult> GetHotels(
        [FromQuery] string? status = null,
        [FromQuery] string? city = null,
        [FromQuery] string? q = null,
        [FromQuery] string? sort = "newest",
        [FromQuery] int page = 1,
        [FromQuery] int pageSize = 10,
        CancellationToken ct = default)
    {
        page = Math.Max(1, page);
        pageSize = Math.Clamp(pageSize, 1, 50);

        var query = _db.Hotels.AsNoTracking();

        if (!string.IsNullOrWhiteSpace(status))
        {
            var matchedStatus = ValidFilterStatuses.FirstOrDefault(s => s.Equals(status.Trim(), StringComparison.OrdinalIgnoreCase));
            if (matchedStatus is null)
                return BadRequest(new { message = "Trạng thái lọc khách sạn không hợp lệ." });

            query = query.Where(h => h.Status == matchedStatus);
        }

        if (!string.IsNullOrWhiteSpace(city))
        {
            var normalizedCity = city.Trim();
            query = query.Where(h => h.City == normalizedCity);
        }

        if (!string.IsNullOrWhiteSpace(q))
        {
            var pattern = $"%{q.Trim()}%";
            query = query.Where(h =>
                EF.Functions.Like(h.Name, pattern)
                || EF.Functions.Like(h.City, pattern)
                || EF.Functions.Like(h.District, pattern)
                || EF.Functions.Like(h.Owner.Email, pattern));
        }

        query = sort?.Trim().ToLowerInvariant() switch
        {
            "oldest" => query.OrderBy(h => h.CreatedAt).ThenBy(h => h.Id),
            "name" => query.OrderBy(h => h.Name).ThenBy(h => h.Id),
            "rating" => query.OrderByDescending(h => h.StarRating).ThenBy(h => h.Id),
            _ => query.OrderByDescending(h => h.CreatedAt).ThenByDescending(h => h.Id)
        };

        var total = await query.CountAsync(ct);
        var items = await query
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .Select(h => new AdminHotelDto(
                h.Id,
                h.OwnerId,
                h.Owner.Email,
                h.Owner.FullName,
                h.Name,
                h.Slug,
                h.City,
                h.District,
                h.Address,
                h.StarRating,
                h.Status,
                h.Featured,
                h.RoomTypes.Count,
                h.CreatedAt,
                h.UpdatedAt))
            .ToListAsync(ct);

        return Ok(new PagedResult<AdminHotelDto>(total, page, pageSize, items));
    }

    // GET /api/admin/hotels/{id} — chi tiết đầy đủ một khách sạn cho form sửa của Admin.
    [HttpGet("{id:int}")]
    public async Task<IActionResult> GetHotel(int id, CancellationToken ct)
    {
        var hotel = await _db.Hotels
            .AsNoTracking()
            .Include(h => h.Owner)
            .FirstOrDefaultAsync(h => h.Id == id, ct);

        if (hotel is null)
            return NotFound(new { message = "Không tìm thấy khách sạn." });

        var roomTypeCount = await _db.RoomTypes.AsNoTracking().CountAsync(rt => rt.HotelId == hotel.Id, ct);

        return Ok(new AdminHotelDetailDto(
            hotel.Id,
            hotel.OwnerId,
            hotel.Owner.Email,
            hotel.Owner.FullName,
            hotel.Name,
            hotel.Slug,
            hotel.City,
            hotel.District,
            hotel.Address,
            hotel.Description,
            hotel.StarRating,
            ControllerHelpers.ParseCsvTokens(hotel.Amenities),
            hotel.Status,
            hotel.Featured,
            roomTypeCount,
            hotel.CreatedAt,
            hotel.UpdatedAt));
    }

    // PUT /api/admin/hotels/{id}/status — duyệt (Active), tạm ngưng (Suspended) hoặc từ chối (Rejected).
    [HttpPut("{id:int}/status")]
    public async Task<IActionResult> UpdateHotelStatus(
        int id,
        [FromBody] AdminHotelStatusRequest request,
        CancellationToken ct)
    {
        var matchedStatus = ValidDecisionStatuses.FirstOrDefault(s => s.Equals(request.Status?.Trim(), StringComparison.OrdinalIgnoreCase));
        if (matchedStatus is null)
            return BadRequest(new { message = "Trạng thái duyệt chỉ nhận Active, Suspended hoặc Rejected." });

        var hotel = await _db.Hotels
            .Include(h => h.Owner)
            .FirstOrDefaultAsync(h => h.Id == id, ct);

        if (hotel is null)
            return NotFound(new { message = "Không tìm thấy khách sạn." });

        hotel.Status = matchedStatus;
        hotel.UpdatedAt = DateTime.UtcNow;

        await _db.SaveChangesAsync(ct);

        var roomTypeCount = await _db.RoomTypes.AsNoTracking().CountAsync(rt => rt.HotelId == hotel.Id, ct);
        return Ok(ToDto(hotel, roomTypeCount));
    }

    // PUT /api/admin/hotels/{id}/featured — bật/tắt gói nổi bật (Featured) cho khách sạn.
    [HttpPut("{id:int}/featured")]
    public async Task<IActionResult> ToggleFeatured(
        int id,
        [FromBody] AdminFeaturedRequest? request = null,
        CancellationToken ct = default)
    {
        var hotel = await _db.Hotels
            .Include(h => h.Owner)
            .FirstOrDefaultAsync(h => h.Id == id, ct);

        if (hotel is null)
            return NotFound(new { message = "Không tìm thấy khách sạn." });

        hotel.Featured = request?.Featured ?? !hotel.Featured;
        hotel.UpdatedAt = DateTime.UtcNow;

        await _db.SaveChangesAsync(ct);

        var roomTypeCount = await _db.RoomTypes.AsNoTracking().CountAsync(rt => rt.HotelId == hotel.Id, ct);
        return Ok(ToDto(hotel, roomTypeCount));
    }

    // POST /api/admin/hotels — Admin tạo khách sạn mới (tự duyệt Active).
    [HttpPost]
    public async Task<IActionResult> CreateHotel(
        [FromBody] AdminHotelUpsertRequest request,
        CancellationToken ct)
    {
        var name = request.Name?.Trim() ?? string.Empty;
        var city = request.City?.Trim() ?? string.Empty;
        var district = request.District?.Trim() ?? string.Empty;
        var address = request.Address?.Trim() ?? string.Empty;
        var description = request.Description?.Trim() ?? string.Empty;

        var errors = ValidateHotelFields(name, city, district, address);
        if (errors.Count > 0)
            return BadRequest(new { message = errors[0], errors });

        var owner = request.OwnerId.HasValue
            ? await _db.Users.AsNoTracking().FirstOrDefaultAsync(u => u.Id == request.OwnerId.Value && u.Role == UserRoles.Owner, ct)
            : null;
        if (owner is null)
            return BadRequest(new { message = "Chủ khách sạn không hợp lệ." });

        var slug = await _slugService.GenerateUniqueHotelSlugAsync(name, null, ct);
        var now = DateTime.UtcNow;

        var hotel = new Hotel
        {
            OwnerId = owner.Id,
            Name = name,
            Slug = slug,
            City = city,
            District = district,
            Address = address,
            Description = description,
            StarRating = request.StarRating,
            Amenities = ControllerHelpers.NormalizeCsv(request.Amenities),
            Status = HotelStatuses.Active,
            Featured = request.Featured ?? false,
            CreatedAt = now,
            UpdatedAt = now
        };

        _db.Hotels.Add(hotel);
        await _db.SaveChangesAsync(ct);

        hotel.Owner = owner;
        return StatusCode(StatusCodes.Status201Created, ToDto(hotel, 0));
    }

    // PUT /api/admin/hotels/{id} — Admin sửa khách sạn (cho đổi OwnerId, bỏ qua Status trong body).
    [HttpPut("{id:int}")]
    public async Task<IActionResult> UpdateHotel(
        int id,
        [FromBody] AdminHotelUpsertRequest request,
        CancellationToken ct)
    {
        var name = request.Name?.Trim() ?? string.Empty;
        var city = request.City?.Trim() ?? string.Empty;
        var district = request.District?.Trim() ?? string.Empty;
        var address = request.Address?.Trim() ?? string.Empty;
        var description = request.Description?.Trim() ?? string.Empty;

        var errors = ValidateHotelFields(name, city, district, address);
        if (errors.Count > 0)
            return BadRequest(new { message = errors[0], errors });

        var owner = request.OwnerId.HasValue
            ? await _db.Users.AsNoTracking().FirstOrDefaultAsync(u => u.Id == request.OwnerId.Value && u.Role == UserRoles.Owner, ct)
            : null;
        if (owner is null)
            return BadRequest(new { message = "Chủ khách sạn không hợp lệ." });

        var hotel = await _db.Hotels.FirstOrDefaultAsync(h => h.Id == id, ct);
        if (hotel is null)
            return NotFound(new { message = "Không tìm thấy khách sạn." });

        hotel.OwnerId = owner.Id;
        hotel.Name = name;
        hotel.City = city;
        hotel.District = district;
        hotel.Address = address;
        hotel.Description = description;
        hotel.StarRating = request.StarRating;
        hotel.Amenities = ControllerHelpers.NormalizeCsv(request.Amenities);
        if (request.Featured.HasValue)
            hotel.Featured = request.Featured.Value;
        hotel.UpdatedAt = DateTime.UtcNow;

        await _db.SaveChangesAsync(ct);

        hotel.Owner = owner;
        var roomTypeCount = await _db.RoomTypes.AsNoTracking().CountAsync(rt => rt.HotelId == hotel.Id, ct);
        return Ok(ToDto(hotel, roomTypeCount));
    }

    // DELETE /api/admin/hotels/{id} — xoá khách sạn chưa có đơn đặt phòng (kèm ảnh và loại phòng).
    [HttpDelete("{id:int}")]
    public async Task<IActionResult> DeleteHotel(int id, CancellationToken ct)
    {
        var hotel = await _db.Hotels.FirstOrDefaultAsync(h => h.Id == id, ct);
        if (hotel is null)
            return NotFound(new { message = "Không tìm thấy khách sạn." });

        var hasBookings = await _db.Bookings.AsNoTracking().AnyAsync(b => b.HotelId == id, ct);
        if (hasBookings)
            return BadRequest(new { message = "Không thể xoá khách sạn đã có đơn đặt phòng." });

        await using var transaction = await _db.Database.BeginTransactionAsync(ct);

        var hotelImages = await _db.HotelImages.Where(hi => hi.HotelId == id).ToListAsync(ct);
        var roomTypes = await _db.RoomTypes.Where(rt => rt.HotelId == id).ToListAsync(ct);
        var roomTypeIds = roomTypes.Select(rt => rt.Id).ToList();
        var roomTypeImages = roomTypeIds.Count > 0
            ? await _db.RoomTypeImages.Where(rti => roomTypeIds.Contains(rti.RoomTypeId)).ToListAsync(ct)
            : [];

        // Xoá ảnh và loại phòng trước vì FK RoomType -> Hotel dùng Restrict.
        _db.RoomTypeImages.RemoveRange(roomTypeImages);
        _db.HotelImages.RemoveRange(hotelImages);
        _db.RoomTypes.RemoveRange(roomTypes);
        _db.Hotels.Remove(hotel);

        await _db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);

        return Ok(new { message = "Đã xoá khách sạn.", id });
    }

    private static List<string> ValidateHotelFields(string name, string city, string district, string address)
    {
        var errors = new List<string>();
        if (name.Length < 2)
            errors.Add("Tên khách sạn phải có ít nhất 2 ký tự.");
        if (city.Length < 2)
            errors.Add("Tên thành phố phải có ít nhất 2 ký tự.");
        if (string.IsNullOrWhiteSpace(district))
            errors.Add("Vui lòng nhập quận/huyện.");
        if (address.Length < 2)
            errors.Add("Địa chỉ khách sạn phải có ít nhất 2 ký tự.");
        return errors;
    }

    private static AdminHotelDto ToDto(Hotel h, int roomTypeCount) =>
        new(
            h.Id,
            h.OwnerId,
            h.Owner.Email,
            h.Owner.FullName,
            h.Name,
            h.Slug,
            h.City,
            h.District,
            h.Address,
            h.StarRating,
            h.Status,
            h.Featured,
            roomTypeCount,
            h.CreatedAt,
            h.UpdatedAt);
}
