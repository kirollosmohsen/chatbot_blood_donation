// ═══════════════════════════════════════════════════════════════════
// .NET Backend Integration — ChatbotService.cs
// كيف تربط الـ Python AI Service بالـ .NET Backend بتاعك
// ═══════════════════════════════════════════════════════════════════

// ── 1. DTOs (Data Transfer Objects) ─────────────────────────────────

public class ChatbotRequestDto
{
    public string UserId       { get; set; }
    public string Message      { get; set; }
    public string Language     { get; set; } = "ar";
    public UserMedicalProfileDto? UserProfile { get; set; }
}

public class UserMedicalProfileDto
{
    public string?       BloodType           { get; set; }
    public int?          Age                 { get; set; }
    public double?       WeightKg            { get; set; }
    public string?       Gender              { get; set; }
    public bool?         HasTattoo           { get; set; }
    public string?       TattooDate          { get; set; }
    public string?       LastDonationDate    { get; set; }
    public bool          IsPregnant          { get; set; } = false;
    public bool          IsBreastfeeding     { get; set; } = false;
    public List<string>  MedicalConditions   { get; set; } = new();
    public List<string>  CurrentMedications  { get; set; } = new();
    public double?       Hemoglobin          { get; set; }
    public bool          RecentSurgery       { get; set; } = false;
    public int?          RecentSurgeryMonths { get; set; }
}

public class ChatbotResponseDto
{
    public string        UserId          { get; set; }
    public string        Reply           { get; set; }
    public string        Intent          { get; set; }
    public double        Confidence      { get; set; }
    public bool?         IsEligible      { get; set; }
    public int?          WaitDays        { get; set; }
    public List<string>  Recommendations { get; set; } = new();
    public string        Timestamp       { get; set; }
}


// ── 2. Service Registration (Program.cs) ────────────────────────────

// In Program.cs:
builder.Services.AddHttpClient<IChatbotService, ChatbotService>(client =>
{
    client.BaseAddress = new Uri("http://localhost:8000"); // Python service URL
    client.DefaultRequestHeaders.Add("x-api-key", "blood-donation-secret-key-2025");
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddScoped<IChatbotService, ChatbotService>();


// ── 3. IChatbotService Interface ─────────────────────────────────────

public interface IChatbotService
{
    Task<ChatbotResponseDto> SendMessageAsync(ChatbotRequestDto request);
    Task ClearHistoryAsync(string userId);
}


// ── 4. ChatbotService Implementation ────────────────────────────────

using System.Net.Http.Json;
using System.Text.Json;

public class ChatbotService : IChatbotService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<ChatbotService> _logger;

    public ChatbotService(HttpClient httpClient, ILogger<ChatbotService> logger)
    {
        _httpClient = httpClient;
        _logger     = logger;
    }

    public async Task<ChatbotResponseDto> SendMessageAsync(ChatbotRequestDto request)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync(
                "/api/chatbot/message", request
            );

            response.EnsureSuccessStatusCode();

            var result = await response.Content
                .ReadFromJsonAsync<ChatbotResponseDto>();

            return result ?? throw new Exception("Empty response from AI service");
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Failed to reach AI Chatbot service");
            // Return a fallback response so the app doesn't crash
            return new ChatbotResponseDto
            {
                UserId    = request.UserId,
                Reply     = "عذراً، الخدمة غير متاحة حالياً. حاول مرة أخرى لاحقاً.",
                Intent    = "error",
                Timestamp = DateTime.UtcNow.ToString("o")
            };
        }
    }

    public async Task ClearHistoryAsync(string userId)
    {
        var body = new { user_id = userId };
        await _httpClient.SendAsync(new HttpRequestMessage(HttpMethod.Delete,
            "/api/chatbot/history")
        {
            Content = JsonContent.Create(body)
        });
    }
}


// ── 5. API Controller ─────────────────────────────────────────────────

[ApiController]
[Route("api/[controller]")]
[Authorize]   // <-- JWT Auth from your existing auth system
public class ChatbotController : ControllerBase
{
    private readonly IChatbotService _chatbotService;
    private readonly IUserService    _userService;

    public ChatbotController(IChatbotService chatbotService, IUserService userService)
    {
        _chatbotService = chatbotService;
        _userService    = userService;
    }

    [HttpPost("message")]
    public async Task<IActionResult> SendMessage([FromBody] SendMessageRequest request)
    {
        var userId = User.FindFirst(ClaimTypes.NameIdentifier)?.Value;
        if (userId == null) return Unauthorized();

        // Optionally load the user's medical profile from your DB
        // so the chatbot can give personalized answers
        var profile = await _userService.GetMedicalProfileAsync(userId);

        var chatRequest = new ChatbotRequestDto
        {
            UserId   = userId,
            Message  = request.Message,
            Language = request.Language ?? "ar",
            UserProfile = profile != null ? new UserMedicalProfileDto
            {
                BloodType          = profile.BloodType,
                Age                = profile.Age,
                WeightKg           = profile.WeightKg,
                Gender             = profile.Gender,
                HasTattoo          = profile.HasTattoo,
                TattooDate         = profile.TattooDate?.ToString("yyyy-MM-dd"),
                LastDonationDate   = profile.LastDonationDate?.ToString("yyyy-MM-dd"),
                IsPregnant         = profile.IsPregnant,
                IsBreastfeeding    = profile.IsBreastfeeding,
                MedicalConditions  = profile.MedicalConditions,
                CurrentMedications = profile.CurrentMedications,
                Hemoglobin         = profile.Hemoglobin,
                RecentSurgery      = profile.RecentSurgery,
            } : null
        };

        var response = await _chatbotService.SendMessageAsync(chatRequest);
        return Ok(response);
    }

    [HttpDelete("history")]
    public async Task<IActionResult> ClearHistory()
    {
        var userId = User.FindFirst(ClaimTypes.NameIdentifier)?.Value;
        if (userId == null) return Unauthorized();

        await _chatbotService.ClearHistoryAsync(userId);
        return Ok(new { message = "History cleared" });
    }
}

// ── 6. Request Model ──────────────────────────────────────────────────

public class SendMessageRequest
{
    public string  Message  { get; set; }
    public string? Language { get; set; } = "ar";
}
