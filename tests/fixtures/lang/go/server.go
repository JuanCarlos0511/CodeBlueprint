// Package server holds traps for the v1 Go regex: generics, function-typed
// parameters, multi-line signatures, named results and interface methods.
package server

import (
	"context"
	"errors"
	"net/http"
	"sync"
)

// Store persists users.
type Store interface {
	Get(ctx context.Context, id string) (*User, error)
	Put(ctx context.Context, u *User) error
}

type User struct {
	ID    string
	Email string
}

type HandlerFunc func(w http.ResponseWriter, r *http.Request) error

type UserID string

type Server struct {
	mu    sync.Mutex
	store Store
}

func NewServer(store Store) *Server {
	return &Server{store: store}
}

func (s *Server) Start(ctx context.Context, addr string) error {
	if addr == "" {
		return errors.New("empty addr")
	}
	return http.ListenAndServe(addr, nil)
}

func (s *Server) Lookup(
	ctx context.Context,
	id string,
) (user *User, err error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.store.Get(ctx, id)
}

func Map[T, U any](items []T, fn func(T) U) []U {
	out := make([]U, 0, len(items))
	for _, it := range items {
		out = append(out, fn(it))
	}
	return out
}

func Retry(attempts int, fn func() error) error {
	var err error
	for i := 0; i < attempts; i++ {
		if err = fn(); err == nil {
			return nil
		}
	}
	return err
}

func Middleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		next.ServeHTTP(w, r)
	})
}

type Stack[T any] struct {
	items []T
}

func (s *Stack[T]) Push(v T) {
	s.items = append(s.items, v)
}
