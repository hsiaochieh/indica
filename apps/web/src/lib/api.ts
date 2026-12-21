/** Thin client for the web API. Errors arrive as message codes with parameters. */

export class ApiFailure extends Error {
  constructor(
    public code: string,
    public params: Record<string, unknown> = {},
    public status = 0,
  ) {
    super(code);
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { 'content-type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiFailure('connection.lost');
  }
  if (!response.ok) {
    let code = `http.${response.status}`;
    let params: Record<string, unknown> = {};
    try {
      const json = await response.json();
      code = json.error?.code ?? code;
      params = json.error?.params ?? {};
    } catch {
      // not a JSON error body
    }
    throw new ApiFailure(code, params, response.status);
  }
  if (response.status === 204) return undefined as T;
  if (!response.headers.get('content-type')?.includes('application/json')) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T = void>(path: string, body?: unknown) => request<T>('POST', path, body ?? {}),
  put: <T = void>(path: string, body: unknown) => request<T>('PUT', path, body),
  patch: <T = void>(path: string, body: unknown) => request<T>('PATCH', path, body),
  delete: <T = void>(path: string) => request<T>('DELETE', path),
};
