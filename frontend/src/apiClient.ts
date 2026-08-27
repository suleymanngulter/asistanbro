/** Shared HTTP client with API key + single 401 retry (ADR-004). */

import axios, { AxiosInstance, AxiosRequestConfig, InternalAxiosRequestConfig } from 'axios';
import { BackendAuth } from './secrets';

type RetriedConfig = InternalAxiosRequestConfig & { _retried401?: boolean };

export function createApiClient(backendUrl: string, auth: BackendAuth) {
    const client: AxiosInstance = axios.create({
        baseURL: backendUrl,
        timeout: 120000,
    });

    client.interceptors.request.use(async (cfg) => {
        const key = await auth.getKey();
        if (key) {
            cfg.headers.set('X-API-Key', key);
        }
        cfg.headers.set('X-Request-ID', crypto.randomUUID());
        return cfg;
    });

    // Single 401 policy for all methods — no validateStatus that would
    // treat 401 as success and skip this interceptor.
    client.interceptors.response.use(
        (response) => response,
        async (err) => {
            const cfg = err.config as RetriedConfig | undefined;
            if (
                err.response?.status === 401 &&
                cfg &&
                !cfg._retried401
            ) {
                cfg._retried401 = true;
                if (await auth.promptForKey()) {
                    return client(cfg as AxiosRequestConfig);
                }
            }
            throw err;
        }
    );

    return {
        getAgents: () => client.get('/agents'),
        ask: (payload: unknown) => client.post('/ask', payload),
    };
}

export type AsistanBroApiClient = ReturnType<typeof createApiClient>;
