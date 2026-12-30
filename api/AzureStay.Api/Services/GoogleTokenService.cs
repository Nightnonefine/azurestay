using System.Text.Json;
using Microsoft.IdentityModel.JsonWebTokens;
using Microsoft.IdentityModel.Protocols;
using Microsoft.IdentityModel.Protocols.OpenIdConnect;
using Microsoft.IdentityModel.Tokens;

namespace AzureStay.Api.Services;

public record GoogleIdentity(string Sub, string Email, string? Name);

public interface IGoogleTokenService
{
    Task<GoogleIdentity?> ValidateIdTokenAsync(string idToken, string clientId, CancellationToken ct = default);
}

// Xác thực Google ID token (Google Identity Services) theo JWKS công khai của Google.
// ConfigurationManager tự cache và làm mới metadata/khoá ký nên không gọi mạng mỗi request.
public class GoogleTokenService : IGoogleTokenService
{
    private const string MetadataAddress = "https://accounts.google.com/.well-known/openid-configuration";
    private static readonly string[] ValidIssuers = ["accounts.google.com", "https://accounts.google.com"];

    private readonly ConfigurationManager<OpenIdConnectConfiguration> _configManager;
    private readonly JsonWebTokenHandler _tokenHandler = new();
    private readonly ILogger<GoogleTokenService> _logger;

    public GoogleTokenService(ILogger<GoogleTokenService> logger)
    {
        _logger = logger;
        _configManager = new ConfigurationManager<OpenIdConnectConfiguration>(
            MetadataAddress,
            new OpenIdConnectConfigurationRetriever(),
            new HttpDocumentRetriever { RequireHttps = true });
    }

    public async Task<GoogleIdentity?> ValidateIdTokenAsync(string idToken, string clientId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(idToken) || string.IsNullOrWhiteSpace(clientId))
            return null;

        try
        {
            var oidcConfig = await _configManager.GetConfigurationAsync(ct);

            var parameters = new TokenValidationParameters
            {
                ValidateIssuerSigningKey = true,
                IssuerSigningKeys = oidcConfig.SigningKeys,
                ValidateIssuer = true,
                ValidIssuers = ValidIssuers,
                ValidateAudience = true,
                ValidAudience = clientId,
                ValidateLifetime = true,
                ClockSkew = TimeSpan.FromSeconds(30)
            };

            var result = await _tokenHandler.ValidateTokenAsync(idToken, parameters);
            if (!result.IsValid || result.Claims is null)
            {
                _logger.LogWarning("Xác thực Google ID token thất bại: {Reason}", result.Exception?.Message);
                return null;
            }

            if (!IsEmailVerified(result.Claims))
            {
                _logger.LogWarning("Google ID token chưa xác minh email (email_verified != true).");
                return null;
            }

            var sub = GetClaimString(result.Claims, "sub")?.Trim();
            var email = GetClaimString(result.Claims, "email")?.Trim();
            var name = GetClaimString(result.Claims, "name")?.Trim();

            if (string.IsNullOrWhiteSpace(sub) || string.IsNullOrWhiteSpace(email))
                return null;

            return new GoogleIdentity(sub, email, string.IsNullOrWhiteSpace(name) ? null : name);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "Không thể xác thực Google ID token.");
            return null;
        }
    }

    private static bool IsEmailVerified(IDictionary<string, object> claims)
    {
        if (!claims.TryGetValue("email_verified", out var raw) || raw is null)
            return false;

        return raw switch
        {
            bool b => b,
            string s => bool.TryParse(s, out var parsed) && parsed,
            JsonElement je => je.ValueKind == JsonValueKind.True
                || (je.ValueKind == JsonValueKind.String && bool.TryParse(je.GetString(), out var parsed) && parsed),
            _ => false
        };
    }

    private static string? GetClaimString(IDictionary<string, object> claims, string name)
    {
        if (!claims.TryGetValue(name, out var raw) || raw is null)
            return null;

        return raw switch
        {
            string s => s,
            JsonElement je when je.ValueKind == JsonValueKind.String => je.GetString(),
            _ => raw.ToString()
        };
    }
}
