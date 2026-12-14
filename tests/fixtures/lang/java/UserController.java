package com.example.users;

import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

/**
 * Traps for the v1 Java regex: control-flow keywords, constructor calls,
 * generic return types with commas, annotations, and nested types.
 */
@RestController
@RequestMapping("/users")
public class UserController {

    private final UserService service;

    public UserController(UserService service) {
        this.service = service;
    }

    @GetMapping
    public List<UserDto> list(@RequestParam(defaultValue = "0") int page) {
        if (page < 0) {
            throw new IllegalArgumentException("page must be >= 0");
        }
        return service.findAll(page);
    }

    @GetMapping("/{id}")
    public ResponseEntity<UserDto> get(@PathVariable long id) {
        Optional<UserDto> user = service.findById(id);
        if (user.isPresent()) {
            return ResponseEntity.ok(user.get());
        } else if (id == 0) {
            return ResponseEntity.badRequest().build();
        }
        return ResponseEntity.notFound().build();
    }

    @PostMapping
    public ResponseEntity<Map<String, Object>> create(
            @RequestBody UserDto dto,
            @RequestHeader("X-Request-Id") String requestId) {
        UserDto saved = service.save(new UserDto(dto.id(), dto.email()));
        return ResponseEntity.ok(Map.of("id", saved.id(), "requestId", requestId));
    }

    public static <T extends Comparable<T>> T max(List<T> items) throws IllegalStateException {
        T best = null;
        for (T item : items) {
            if (best == null || item.compareTo(best) > 0) {
                best = item;
            }
        }
        if (best == null) {
            throw new IllegalStateException("empty");
        }
        return best;
    }

    public record UserDto(long id, String email) {
        String domain() {
            return email.substring(email.indexOf('@') + 1);
        }
    }

    interface UserService {
        List<UserDto> findAll(int page);

        Optional<UserDto> findById(long id);

        UserDto save(UserDto dto);
    }

    enum Status {
        ACTIVE,
        BLOCKED;

        boolean isActive() {
            return this == ACTIVE;
        }
    }
}
