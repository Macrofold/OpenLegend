import { captureHttpErrorDiagnostics, captureResponseRateLimits } from './http-diagnostics.js';
import { afterNetworkResourcesClose, NetworkError } from '@open-legend/network';
import { providerOwner, providerText, uncertainHttpStatus } from './provider-http.js';
import {
  prepareSchema,
  decodeJudge,
  decodeUsage,
  digest,
  InvalidData,
  record,
  serialize,
  prepareQuestions,
  validateJudgmentSize,
  jsonCaptureBytes,
  jsonTextCaptureBytes,
} from './validation.js';
import {
  captureModelPrices,
  estimateCostUsd,
  modelTokenPrices,
  openAiResponsesRates,
} from './usage.js';
import { generationRequestAccounting } from './request-accounting.js';
import type {
  AiClient,
  AiClientConfig,
  AiFailureOutcome,
  AiProvider,
  AiReceipt,
  AiResult,
  GenerateRequest,
  JudgeRequest,
  JudgeValue,
  ProviderConfig,
  RequestControl,
} from './types.js';

const DEFAULTS = {
  jev: { model: 'jev-1.13.0', endpoint: 'https://api.typesafe.ai/v1/systemone' },
  openai: { model: 'gpt-5.6-luna', endpoint: 'https://api.openai.com/v1/responses' },
};

class OutcomeError extends Error {
  constructor(
    readonly outcome: AiFailureOutcome,
    readonly reason: string,
    readonly uncertain = false,
  ) {
    super(reason);
  }
}

function limit(value: number | undefined, fallback: number, maximum: number): number {
  if (value === undefined) return fallback;
  if (!Number.isSafeInteger(value) || value < 1 || value > maximum)
    throw new Error('Invalid AI client limit');
  return value;
}

function validEndpoint(endpoint: string): boolean {
  try {
    const url = new URL(endpoint);
    return url.protocol === 'https:' && !url.username && !url.password && !url.hash;
  } catch {
    return false;
  }
}

function httpError(status: number): OutcomeError {
  if (status === 401 || status === 403)
    return new OutcomeError('unavailable', 'provider_credentials_rejected');
  if (status === 404) return new OutcomeError('unavailable', 'provider_or_model_unavailable');
  if (status === 429 || status === 529)
    return new OutcomeError('unavailable', 'provider_rate_limited');
  if (uncertainHttpStatus(status))
    return new OutcomeError('uncertain', 'provider_completion_unknown', true);
  if (status === 400 || status === 413 || status === 422)
    return new OutcomeError('invalid', 'provider_rejected_request');
  return new OutcomeError('failed', 'provider_http_error');
}

function openAiResponseStatus(response: Record<string, unknown>) {
  const status = response['status'];
  if (status === 'incomplete' || status === 'failed' || status === 'cancelled') return status;
  if (
    status === 'completed' &&
    (response['error'] === undefined || response['error'] === null) &&
    (response['incomplete_details'] === undefined || response['incomplete_details'] === null)
  )
    return status;
  return undefined;
}

/** Server-only transport boundary. It does not schedule, retry, reserve budgets, or authorize world changes. */
export function createAiClient(config: AiClientConfig = {}): AiClient {
  const timeoutMs = limit(config.timeoutMs, 20_000, 300_000);
  const maxRequestBytes = limit(config.maxRequestBytes, 500_000, 1_048_576);
  const maxResponseBytes = limit(config.maxResponseBytes, 262_144, 2_097_152);
  const maxOutputTokens = limit(config.maxOutputTokens, 2048, 16_384);
  const network = providerOwner(config.network, config.fetch);
  // Capture server configuration; later caller mutation must not change an admitted request.
  const capture = <T extends ProviderConfig>(provider: 'jev' | 'openai', options: T | undefined) =>
    options
      ? Object.freeze({
          ...options,
          prices: options.prices ? Object.freeze({ ...options.prices }) : undefined,
          modelPrices: captureModelPrices(
            options.modelPrices ??
              (options.prices
                ? [{ model: options.model ?? DEFAULTS[provider].model, prices: options.prices }]
                : []),
          ),
        })
      : undefined;
  const providerConfigs = {
    jev: capture('jev', config.jev),
    openai: capture('openai', config.openai),
  };

  async function run<T>(
    provider: Exclude<AiProvider, 'macrofold'>,
    request: RequestControl,
    context: unknown,
    prepare: (
      model: string,
      contextJson: string,
      ownSchema: (release: (() => void) | undefined) => void,
      captureResult: <R>(bytes: number, build: () => R) => R,
    ) => { body: unknown; decode: (data: unknown) => T },
  ): Promise<AiResult<T>> {
    const started = Date.now();
    const options: ProviderConfig | undefined = providerConfigs[provider];
    const model =
      (provider === 'openai' ? (request as GenerateRequest).model : undefined) ??
      options?.model ??
      DEFAULTS[provider].model;
    const endpoint = options?.endpoint ?? DEFAULTS[provider].endpoint;
    const receipt: AiReceipt = {
      requestId: request.requestId,
      provider,
      requestedModel: model,
      model,
      modelVersionStatus: 'unavailable',
      contextDigest: digest('invalid_context'),
      startedAt: new Date(started).toISOString(),
      completedAt: new Date(started).toISOString(),
      latencyMs: 0,
      dispatched: false,
      completionUncertain: false,
    };
    let httpFailure: OutcomeError | undefined;
    let responsesTerminal = false;
    let releaseSchema: (() => void) | undefined;
    let contextAllocation: { release(): void } | undefined;
    const allocations: { release(): void }[] = [];
    let resultAllocation: { release(): void } | undefined;
    let resourcesPending = false;
    let releaseWhenClosed: (() => void) | undefined;
    const reserve = (bytes: number) => {
      const allocation = request.allocation?.reserveBytes(bytes);
      if (allocation) allocations.push(allocation);
      return allocation;
    };
    const captureResult = <R>(bytes: number, build: () => R): R => {
      resultAllocation = request.allocation?.reserveBytes(bytes);
      return build();
    };
    const finish = () => {
      receipt.completedAt = new Date().toISOString();
      receipt.latencyMs = Math.max(0, Date.now() - started);
    };
    try {
      if (
        typeof request.requestId !== 'string' ||
        !request.requestId ||
        request.requestId.length > 256
      )
        throw new InvalidData('invalid_request_id');
      contextAllocation = request.allocation?.reserveBytes(jsonCaptureBytes(context));
      let contextJson = serialize(context, maxRequestBytes);
      receipt.contextDigest = digest(contextJson);
      if (provider === 'openai' && typeof context === 'string') {
        // Generation sends the original text. This quoted copy exists only
        // for the digest, so its last use precedes schema compilation.
        contextJson = '';
        contextAllocation?.release();
        contextAllocation = undefined;
      }
      if (request.signal?.aborted) throw new OutcomeError('cancelled', 'caller_cancelled');
      if (
        request.deadlineMs !== undefined &&
        (!Number.isFinite(request.deadlineMs) || request.deadlineMs <= started)
      )
        throw new OutcomeError('failed', 'deadline_expired');
      if (!options?.apiKey?.trim())
        throw new OutcomeError('unavailable', 'provider_not_configured');
      if (!validEndpoint(endpoint) || !model || model.length > 128 || /[\r\n]/.test(options.apiKey))
        throw new OutcomeError('unavailable', 'invalid_provider_configuration');
      if (request.allocation && provider === 'jev')
        reserve(2 * jsonCaptureBytes((request as JudgeRequest).questions));
      const prepared = prepare(
        model,
        contextJson,
        (release) => {
          releaseSchema = release;
        },
        captureResult,
      );
      // Each serializer's clone ends before transport. Only the escaped wire
      // string survives; transfer its exact UTF-16 backing before escrow ends.
      let body: string;
      const serializing = request.allocation?.reserveBytes(jsonCaptureBytes(prepared.body));
      try {
        body = serialize(prepared.body, maxRequestBytes);
        receipt.providerRequestDigest = digest(body);
        if (provider === 'openai') {
          body = '';
          body = serialize(prepared.body, maxRequestBytes, { preserveKeyOrder: true });
          const generation = request as GenerateRequest;
          const captured = prepared.body as Record<string, unknown>;
          receipt.requestAccounting = generationRequestAccounting(generation, model, {
            input: {
              instructions: captured['instructions'],
              input: captured['input'],
              text: captured['text'],
            },
            transport: body,
            maxOutputTokens: captured['max_output_tokens'] as number,
          });
        }
        if (request.allocation) reserve(64 + 2 * body.length);
      } finally {
        serializing?.release();
      }
      const remaining = Math.min(
        timeoutMs,
        (request.deadlineMs ?? started + timeoutMs) - Date.now(),
      );
      if (remaining <= 0) throw new OutcomeError('failed', 'deadline_expired');
      const value = await network.run(
        {
          timeoutMs: Math.max(1, Math.floor(remaining)),
          deadlineAtMs: request.deadlineMs,
          signal: request.signal,
        },
        async (operation): Promise<T> => {
          resourcesPending = true;
          let responseText: { release(): void } | undefined;
          let responseGraph: { release(): void } | undefined;
          try {
            operation.throwIfStopped();
            // The network owner's bounded bytes and decoded text can overlap.
            // Admit the complete body before any response is transferred.
            responseText = request.allocation?.reserveBytes(6 * maxResponseBytes + 64 * 1024);
            const raw = await providerText(
              operation,
              {
                publication: request.publication,
                onDispatch: () => {
                  receipt.dispatched = true;
                },
                url: endpoint,
                init: {
                  method: 'POST',
                  headers: {
                    'Content-Type': 'application/json',
                    Authorization: `Bearer ${options.apiKey}`,
                  },
                  body,
                  redirect: 'error',
                },
                bodyPolicy: { kind: 'bounded', maxBytes: maxResponseBytes },
              },
              (metadata) => {
                receipt.httpStatus = metadata.status;
                captureResponseRateLimits(receipt, metadata.headers);
                const traceId = metadata.headers.get('x-request-id');
                if (traceId && /^[\w.:-]{1,256}$/.test(traceId))
                  receipt.providerRequestId = traceId;
                if (metadata.status < 200 || metadata.status >= 300)
                  httpFailure = httpError(metadata.status);
              },
              request.allocation?.reserveBytes,
            );
            if (httpFailure) {
              // Error identifiers are optional diagnostics. A carrier-heavy
              // error JSON still needs admission; refusal preserves HTTP outcome.
              let diagnostics: { release(): void } | undefined;
              try {
                diagnostics = request.allocation?.reserveBytes(jsonTextCaptureBytes(raw));
                captureHttpErrorDiagnostics(raw, receipt);
              } catch {
                // Diagnostic admission cannot replace the known HTTP refusal.
              } finally {
                diagnostics?.release();
              }
              throw httpFailure;
            }
            let data: unknown;
            responseGraph = request.allocation?.reserveBytes(jsonTextCaptureBytes(raw));
            try {
              data = JSON.parse(raw);
            } catch {
              throw new InvalidData('invalid_response_json');
            }
            // Bound nesting before decoder/schema traversal as well as bounding bytes on the wire.
            const responseWorkspace = request.allocation?.reserveBytes(jsonTextCaptureBytes(raw));
            try {
              serialize(data, maxResponseBytes);
            } finally {
              responseWorkspace?.release();
            }
            if (record(data)) {
              responsesTerminal = provider === 'openai' && openAiResponseStatus(data) !== undefined;
              if (typeof data.model === 'string' && /^[\w./:-]{1,128}$/.test(data.model)) {
                receipt.model = data.model;
                receipt.modelVersionStatus = 'reported';
              }
              if (typeof data.id === 'string' && /^[\w.:-]{1,256}$/.test(data.id))
                receipt.providerRequestId = data.id;
              const usage = decodeUsage(data);
              if (usage) {
                receipt.usage = usage;
                const reported = receipt.modelVersionStatus === 'reported';
                const canPrice =
                  provider === 'jev'
                    ? reported || data.model === undefined
                    : responsesTerminal && reported;
                if (canPrice) {
                  const prices = modelTokenPrices(options.modelPrices ?? [], model, receipt.model);
                  const rates =
                    provider === 'openai' && prices
                      ? openAiResponsesRates(model, prices, usage.inputTokens)
                      : prices;
                  const cost = estimateCostUsd(usage, rates);
                  if (cost !== undefined) receipt.estimatedCostUsd = cost;
                }
              }
            }
            const decoded = prepared.decode(data);
            operation.throwIfStopped();
            return decoded;
          } finally {
            afterNetworkResourcesClose(operation, () => {
              responseGraph?.release();
              responseText?.release();
              resourcesPending = false;
              releaseWhenClosed?.();
            });
          }
        },
      );
      if (resultAllocation && value !== null && typeof value === 'object') {
        request.allocation!.retain(value, resultAllocation);
        resultAllocation = undefined;
      }
      finish();
      return { outcome: 'value', value, receipt };
    } catch (error) {
      const normalized =
        httpFailure ??
        (error instanceof NetworkError &&
        ['body_too_large', 'invalid_encoding', 'body_length_mismatch'].includes(error.kind)
          ? new OutcomeError(
              'invalid',
              error.kind === 'body_too_large' ? 'response_too_large' : 'invalid_response_encoding',
            )
          : error instanceof NetworkError && error.kind === 'cancelled'
            ? new OutcomeError('cancelled', 'caller_cancelled', receipt.dispatched)
            : error instanceof NetworkError && error.kind === 'deadline_exceeded'
              ? new OutcomeError(
                  receipt.dispatched ? 'uncertain' : 'failed',
                  'deadline_exceeded',
                  receipt.dispatched,
                )
              : error instanceof OutcomeError
                ? error
                : error instanceof InvalidData
                  ? new OutcomeError('invalid', error.code)
                  : new OutcomeError(
                      receipt.dispatched ? 'uncertain' : 'failed',
                      receipt.dispatched
                        ? 'transport_completion_unknown'
                        : 'request_preparation_failed',
                      receipt.dispatched,
                    ));
      receipt.completionUncertain =
        provider === 'openai' && receipt.dispatched && !httpFailure
          ? !responsesTerminal
          : normalized.uncertain;
      finish();
      return { outcome: normalized.outcome, reason: normalized.reason, receipt };
    } finally {
      const release = () => {
        contextAllocation?.release();
        releaseSchema?.();
        resultAllocation?.release();
        for (const allocation of allocations) allocation.release();
      };
      if (resourcesPending) releaseWhenClosed = release;
      else release();
    }
  }

  return {
    judge(request: JudgeRequest): Promise<AiResult<JudgeValue>> {
      return run('jev', request, request.state, (model, contextJson, _ownSchema, captureResult) => {
        if (
          typeof request.state !== 'string' &&
          !record(request.state) &&
          !Array.isArray(request.state)
        )
          throw new InvalidData('invalid_judgment_state');
        const questions = prepareQuestions(request.questions, maxRequestBytes);
        validateJudgmentSize(request.state, questions);
        return {
          body: { model, state: JSON.parse(contextJson) as unknown, questions },
          decode: (data) =>
            captureResult(
              request.allocation ? jsonCaptureBytes(data) + jsonCaptureBytes(questions) : 0,
              () => decodeJudge(data, questions),
            ),
        };
      });
    },
    generate<T>(request: GenerateRequest): Promise<AiResult<T>> {
      return run(
        'openai',
        request,
        request.context,
        (model, contextJson, ownSchema, captureResult) => {
          if (
            request.macrofoldDeployment !== undefined ||
            request.macrofoldOutputMode !== undefined
          )
            throw new InvalidData('macrofold_deployment_requires_macrofold');
          if (!request.task?.trim() || !request.instructions?.trim())
            throw new InvalidData('invalid_generation_instructions');
          const name =
            request.schemaName ?? request.task.replace(/[^a-zA-Z0-9_-]/g, '_').slice(0, 64);
          if (!/^[a-zA-Z0-9_-]{1,64}$/.test(name)) throw new InvalidData('invalid_schema_name');
          const { schema, validate, release } = prepareSchema(
            request.schema,
            maxRequestBytes,
            request.allocation?.reserveBytes,
            request.allocation?.borrow,
          );
          ownSchema(release);
          const outputLimit = request.maxOutputTokens ?? maxOutputTokens;
          if (
            !Number.isSafeInteger(outputLimit) ||
            outputLimit < 1 ||
            outputLimit > maxOutputTokens
          )
            throw new InvalidData('output_limit_exceeded');
          const body: Record<string, unknown> = {
            model,
            instructions: request.instructions,
            input: typeof request.context === 'string' ? request.context : contextJson,
            store: false,
            service_tier: 'default',
            max_output_tokens: outputLimit,
            text: { format: { type: 'json_schema', name, strict: true, schema } },
          };
          const effort = request.reasoningEffort ?? providerConfigs.openai?.reasoningEffort;
          if (effort) body.reasoning = { effort };
          return {
            body,
            decode(data: unknown): T {
              const status = record(data) ? openAiResponseStatus(data) : undefined;
              if (status === 'incomplete') throw new InvalidData('generation_incomplete');
              if (status === 'failed') throw new OutcomeError('failed', 'generation_failed');
              if (status === 'cancelled')
                throw new OutcomeError('cancelled', 'generation_cancelled');
              if (status !== 'completed')
                throw new OutcomeError('uncertain', 'generation_not_completed', true);
              if (!record(data) || !Array.isArray(data.output))
                throw new InvalidData('invalid_generation_response');
              const texts: string[] = [];
              for (const item of data.output) {
                if (!record(item)) throw new InvalidData('invalid_generation_response');
                if (item.type === 'reasoning') continue;
                if (
                  item.type !== 'message' ||
                  (item.status !== undefined && item.status !== 'completed') ||
                  (item.role !== undefined && item.role !== 'assistant') ||
                  !Array.isArray(item.content)
                )
                  throw new InvalidData('invalid_generation_response');
                for (const part of item.content) {
                  if (!record(part)) throw new InvalidData('invalid_generation_response');
                  if (part.type === 'refusal')
                    throw new OutcomeError('refused', 'provider_refused');
                  if (part.type !== 'output_text' || typeof part.text !== 'string')
                    throw new InvalidData('invalid_generation_response');
                  texts.push(part.text);
                }
              }
              if (texts.length === 0) throw new InvalidData('missing_generation_text');
              const text = texts.join('');
              const value: unknown = captureResult(
                request.allocation ? 2 * jsonTextCaptureBytes(text) : 0,
                () => {
                  try {
                    return JSON.parse(text) as unknown;
                  } catch {
                    throw new InvalidData('invalid_generated_json');
                  }
                },
              );
              serialize(value, maxResponseBytes);
              if (!validate(value)) throw new InvalidData('generation_schema_mismatch');
              return value as T;
            },
          };
        },
      );
    },
  };
}
