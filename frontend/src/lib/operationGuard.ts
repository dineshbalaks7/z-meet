/** Mutations run only in event handlers. Pending requests survive remount/refresh. */
const pending = new Map<string, Promise<unknown>>();
const journalName = "z-meet-operation-journal-v1";

interface JournalEntry {
  startedAt: number;
  state: "pending" | "uncertain";
}

function journal(): Record<string, JournalEntry> {
  try {
    return JSON.parse(localStorage.getItem(journalName) || "{}");
  } catch {
    return {};
  }
}

function save(value: Record<string, JournalEntry>) {
  try {
    localStorage.setItem(journalName, JSON.stringify(value));
  } catch {
    /* In-memory single-flight still applies. */
  }
}

export class UncertainOperationError extends Error {
  constructor(public operationKey: string, message?: string) {
    super(
      message ||
        "An earlier request may still be running. Check its status before explicitly allowing another attempt."
    );
  }
}

export function operationKey(kind: string, resource: string): string {
  let hash = 2166136261;
  for (const char of resource) {
    hash ^= char.charCodeAt(0);
    hash = Math.imul(hash, 16777619);
  }
  return `${kind}:${(hash >>> 0).toString(16)}`;
}

export function acknowledgeOperation(key: string) {
  const value = journal();
  delete value[key];
  save(value);
}

export function markOperationUncertain(key: string) {
  save({ ...journal(), [key]: { startedAt: Date.now(), state: "uncertain" } });
}

export function unsettledOperation(key: string) {
  return !!journal()[key];
}

export function runUserOperation<T>(
  key: string,
  request: () => Promise<T>
): Promise<T> {
  const existing = pending.get(key);
  if (existing) return existing as Promise<T>;
  if (journal()[key]) return Promise.reject(new UncertainOperationError(key));

  save({ ...journal(), [key]: { startedAt: Date.now(), state: "pending" } });

  const task = Promise.resolve()
    .then(request)
    .then(result => {
      acknowledgeOperation(key);
      return result;
    })
    .catch((error: unknown) => {
      const status = (error as { response?: { status?: number } })?.response
        ?.status;
      if (status && status >= 400 && status < 500 && status !== 408) {
        acknowledgeOperation(key);
      } else {
        markOperationUncertain(key);
      }
      throw error;
    })
    .finally(() => pending.delete(key));

  pending.set(key, task);
  return task;
}
