import * as vscode from 'vscode';
import axios, { AxiosError } from 'axios';
import { getConfig } from './config';
import { AsistanBroWebview } from './webview';
import { BackendAuth } from './secrets';
import { createApiClient } from './apiClient';

export function activate(context: vscode.ExtensionContext) {
    const extensionUri = context.extensionUri;
    const auth = new BackendAuth(context);

    context.subscriptions.push(
        vscode.commands.registerCommand('asistanbro.setApiKey', async () => {
            const ok = await auth.promptForKey();
            if (ok) {
                vscode.window.showInformationMessage('API key saved to SecretStorage.');
            }
        }),
        vscode.commands.registerCommand('asistanbro.clearApiKey', async () => {
            await auth.clearKey();
            vscode.window.showInformationMessage('API key cleared.');
        })
    );

    const disposable = vscode.commands.registerCommand('asistanbro.ask', async () => {
        const config = getConfig();
        const api = createApiClient(config.backendUrl, auth);

        let availableAgents: string[] = [];
        try {
            const response = await api.getAgents();
            availableAgents = Object.keys(response.data.agents || {});
        } catch (error) {
            console.warn('Could not fetch agents:', error);
        }

        const userQuery = await vscode.window.showInputBox({
            placeHolder: 'Ask a coding question — cache keeps costs down…',
            prompt: 'AsistanBro: Ask'
        });

        if (!userQuery || !userQuery.trim()) {
            return;
        }

        let selectedAgents: string[] = [];
        if (availableAgents.length > 0) {
            const agentItems = availableAgents.map(agentName => ({
                label: agentName.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase()),
                picked: false,
                agentName: agentName
            }));

            const selected = await vscode.window.showQuickPick(
                agentItems.map(item => ({
                    ...item,
                    label: `$(check) ${item.label}`,
                    kind: vscode.QuickPickItemKind.Default
                })),
                {
                    canPickMany: true,
                    placeHolder: 'Select agents (leave empty for normal mode)'
                }
            );

            if (selected) {
                selectedAgents = selected.map(item => item.agentName);
            }
        }

        const editor = vscode.window.activeTextEditor;
        const selectedCode = editor ? editor.document.getText(editor.selection) : '';

        AsistanBroWebview.createOrShow(extensionUri);

        vscode.window.withProgress({
            location: vscode.ProgressLocation.Notification,
            title: 'AsistanBro is thinking…',
            cancellable: false
        }, async (progress) => {
            try {
                progress.report({ increment: 0, message: 'Sending query…' });

                const requestPayload: Record<string, unknown> = {
                    prompt: userQuery.trim(),
                    project_context: selectedCode
                };

                if (selectedAgents.length > 0) {
                    requestPayload.agents = selectedAgents;
                } else {
                    requestPayload.provider = config.defaultProvider;
                    requestPayload.model = config.defaultModel;
                }

                const response = await api.ask(requestPayload);

                progress.report({ increment: 50, message: 'Receiving response…' });

                const { answer, cached, provider, model, agents_used, agent_responses } = response.data;

                AsistanBroWebview.updateContent(
                    answer,
                    cached,
                    provider,
                    model,
                    agents_used,
                    agent_responses
                );

                progress.report({ increment: 100, message: 'Done!' });

                const cacheStatus = cached ? '✅ From cache' : '🤖 From AI';
                vscode.window.showInformationMessage(
                    `${cacheStatus} response ready — shown in the webview panel.`,
                    { modal: false }
                );

            } catch (error) {
                let errorMessage = 'Something went wrong.';

                if (axios.isAxiosError(error)) {
                    const axiosError = error as AxiosError;

                    if (axiosError.code === 'ECONNREFUSED' || axiosError.code === 'ENOTFOUND') {
                        errorMessage = `Could not reach the backend. Make sure it is running at ${config.backendUrl}.`;
                    } else if (axiosError.response?.status === 503) {
                        const retryAfter = axiosError.response.headers['retry-after'];
                        errorMessage = retryAfter
                            ? `Provider busy: retry in ~${retryAfter}s.`
                            : 'Provider is currently unavailable (circuit open).';
                    } else if (axiosError.response?.status === 429) {
                        const retryAfter = axiosError.response.headers['retry-after'];
                        errorMessage = retryAfter
                            ? `Rate limit exceeded. Retry in ~${retryAfter}s.`
                            : 'Rate limit exceeded. Try again shortly.';
                    } else if (axiosError.response?.status === 401) {
                        errorMessage = 'API key missing or invalid. Run: AsistanBro: Set API Key';
                    } else if (axiosError.response) {
                        errorMessage = `Backend error: ${axiosError.response.status} - ${axiosError.response.statusText}`;
                        if (axiosError.response.data && typeof axiosError.response.data === 'object') {
                            const data = axiosError.response.data as { detail?: string };
                            if (data.detail) {
                                errorMessage += ` - ${data.detail}`;
                            }
                        }
                    } else if (axiosError.request) {
                        errorMessage = 'No response from backend. The request may have timed out.';
                    } else {
                        errorMessage = `Request error: ${axiosError.message}`;
                    }
                } else if (error instanceof Error) {
                    errorMessage = `Error: ${error.message}`;
                }

                vscode.window.showErrorMessage(errorMessage, { modal: true });

                AsistanBroWebview.updateContent(
                    `## Error\n\n${errorMessage}\n\nPlease ensure the backend is running and configured correctly.`,
                    false
                );
            }
        });
    });

    context.subscriptions.push(disposable);
}
