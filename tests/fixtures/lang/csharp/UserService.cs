// Traps for the v1 C# regex: generic methods, constructor calls and throw
// expressions that look like declarations, expression-bodied members,
// generic return types with commas, records and nested classes.
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Example.Users;

public interface IUserRepository
{
    Task<User?> FindAsync(int id, CancellationToken ct = default);
    void Add(User user);
}

public record User(int Id, string Email);

public enum Role
{
    Admin,
    Member,
}

public struct Point
{
    public int X;
    public int Y;
}

public class UserService
{
    private readonly IUserRepository _repo;
    private readonly Dictionary<int, User> _cache = new();

    public UserService(IUserRepository repo)
    {
        _repo = repo ?? throw new ArgumentNullException(nameof(repo));
    }

    public string Name { get; set; } = "users";

    public async Task<User?> GetUserAsync(int id, CancellationToken ct = default)
    {
        if (_cache.TryGetValue(id, out var cached))
        {
            return cached;
        }
        var user = await _repo.FindAsync(id, ct);
        if (user is null)
        {
            throw new InvalidOperationException($"User {id} not found");
        }
        return user;
    }

    public T Get<T>(string key) where T : class
    {
        return default!;
    }

    public IReadOnlyDictionary<int, User> Snapshot() => _cache;

    public static User Create(
        int id,
        string email)
    {
        return new User(id, email);
    }

    private sealed class CacheEntry
    {
        public DateTime ExpiresAt { get; init; }

        public bool IsExpired(DateTime now) => now >= ExpiresAt;
    }
}
