/** SecretStorage wrapper for backend API key (ADR-004). */

import * as vscode from 'vscode';

const SECRET_KEY = 'asistanbro.apiKey';

export class BackendAuth {
    constructor(private readonly context: vscode.ExtensionContext) {}

    async getKey(): Promise<string | undefined> {
        return this.context.secrets.get(SECRET_KEY);
    }

    async setKey(key: string): Promise<void> {
        await this.context.secrets.store(SECRET_KEY, key);
    }

    async clearKey(): Promise<void> {
        await this.context.secrets.delete(SECRET_KEY);
    }

    /** Prompt and store key. password:true hides input. */
    async promptForKey(): Promise<boolean> {
        const key = await vscode.window.showInputBox({
            prompt: 'AsistanBro backend API key — stored encrypted in SecretStorage',
            password: true,
            ignoreFocusOut: true,
        });
        if (!key) {
            return false;
        }
        await this.setKey(key);
        return true;
    }
}
