// NestJS-style service. Traps: decorators, control-flow keywords inside method
// bodies, multi-line signatures, union return types, abstract and static members.
import { Injectable, NotFoundException } from '@nestjs/common';
import { CreateUserDto, User } from './user.entity';

export interface UserRepository {
  findAll(): Promise<User[]>;
  findById(id: string): Promise<User | undefined>;
}

export type UserId = string;

export enum Role {
  Admin = 'admin',
  Member = 'member',
}

@Injectable()
export class UsersService {
  private readonly cache = new Map<string, User>();

  constructor(private readonly repo: UserRepository) {}

  async findAll(): Promise<User[]> {
    const users = await this.repo.findAll();
    for (const user of users) {
      this.cache.set(user.id, user);
    }
    return users;
  }

  findOne(id: string): User | undefined {
    if (this.cache.has(id)) {
      return this.cache.get(id);
    }
    return undefined;
  }

  async getUser(id: string): Promise<User> {
    const user = await this.repo.findById(id);
    if (!user) {
      throw new NotFoundException(`User ${id} not found`);
    }
    return user;
  }

  async create(
    dto: CreateUserDto,
    role: Role = Role.Member,
  ): Promise<User> {
    const user = { ...dto, id: crypto.randomUUID(), role };
    this.cache.set(user.id, user);
    return user;
  }

  private static normalize(email: string): string {
    return email.trim().toLowerCase();
  }
}

export abstract class BaseWorker<T> {
  protected abstract load(): Promise<T[]>;

  run(): void {
    while (this.pending()) {
      this.tick();
    }
  }

  protected pending(): boolean {
    return false;
  }

  protected tick(): void {}
}
