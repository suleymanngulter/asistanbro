/** Configuration management for AsistanBro extension. */

import * as vscode from 'vscode';

export interface AsistanBroConfig {
    backendUrl: string;
    defaultProvider: string;
    defaultModel: string;
}

function normalizeBackendUrl(url: string): string {
    return url.replace(/\/+$/, '');
}

export function getConfig(): AsistanBroConfig {
    const config = vscode.workspace.getConfiguration('asistanbro');
    const provider = config.get<string>('defaultProvider', 'groq');
    const fallbackModel = provider === 'gemini'
        ? 'gemini-1.5-flash'
        : 'llama-3.3-70b-versatile';
    
    return {
        backendUrl: normalizeBackendUrl(config.get<string>('backendUrl', 'http://localhost:8000')),
        defaultProvider: provider,
        defaultModel: config.get<string>('defaultModel', fallbackModel)
    };
}

export function updateConfig(updates: Partial<AsistanBroConfig>): Thenable<void> {
    const config = vscode.workspace.getConfiguration('asistanbro');
    
    const updatesToApply: { [key: string]: any } = {};
    
    if (updates.backendUrl !== undefined) {
        updatesToApply['backendUrl'] = updates.backendUrl;
    }
    if (updates.defaultProvider !== undefined) {
        updatesToApply['defaultProvider'] = updates.defaultProvider;
    }
    if (updates.defaultModel !== undefined) {
        updatesToApply['defaultModel'] = updates.defaultModel;
    }
    
    return config.update('asistanbro', updatesToApply, vscode.ConfigurationTarget.Global);
}
