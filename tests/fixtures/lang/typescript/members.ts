// Class and interface members. Traps: fields that hold functions, accessors,
// overloaded constructors, optional, private and computed names, static blocks,
// comments inside signatures, and interface members without a name.
import type { FastifyReply, FastifyRequest } from 'fastify';

export class AttendanceController {
  static #instances = 0;
  readonly room?: string;
  total!: number;

  static {
    const bump = () => AttendanceController.#instances++;
    bump();
  }

  constructor();
  constructor(total: number);
  constructor(total = 0) {
    this.total = total;
  }

  save = async (request: FastifyRequest, reply: FastifyReply): Promise<void> => {
    const parse = (body: unknown) => body;
    reply.send(parse(request.body));
  };

  onError: (error: Error) => void = (error) => {
    console.error(error);
  };

  get size(): number {
    return this.total;
  }

  set size(value: number) {
    this.total = value;
  }

  find?(id: string /* uuid */, limit?: number): string[];

  *[Symbol.iterator](): Iterator<number> {
    yield this.total;
  }

  #reset(): void {}
}

export interface Repository<T> extends Iterable<T> {
  new (url: string): Repository<T>;
  (id: string): T;
  [key: string]: unknown;
  readonly size: number;
  get ready(): boolean;
  remove?(id: string): void;
  on: (event: 'change' | 'error', listener: () => void) => void;
}
