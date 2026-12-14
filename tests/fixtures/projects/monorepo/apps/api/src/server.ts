// Fastify + TypeScript backend: v1 reports "unknown" for this package.
import Fastify, { FastifyInstance, FastifyReply, FastifyRequest } from 'fastify';
import { formatDate } from '@acme/shared';

interface ProgressParams {
  professorId: string;
}

export function buildServer(): FastifyInstance {
  const app = Fastify({ logger: true });
  registerSyncRoutes(app);
  return app;
}

export function registerSyncRoutes(app: FastifyInstance): void {
  app.get<{ Params: ProgressParams }>('/sync/progress/:professorId', getProgress);
  app.post('/sync/start', async (request, reply) => {
    reply.code(202).send({ started: formatDate(new Date()) });
  });
}

async function getProgress(
  request: FastifyRequest<{ Params: ProgressParams }>,
  reply: FastifyReply,
): Promise<void> {
  reply.send({ professorId: request.params.professorId, progress: 0.5 });
}
