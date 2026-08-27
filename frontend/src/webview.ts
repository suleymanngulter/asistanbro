/** Webview panel for displaying AI responses. */

import * as vscode from 'vscode';
import * as path from 'path';

export class AsistanBroWebview {
    private static currentPanel: vscode.WebviewPanel | undefined = undefined;
    
    public static createOrShow(extensionUri: vscode.Uri) {
        const column = vscode.window.activeTextEditor
            ? vscode.window.activeTextEditor.viewColumn
            : undefined;
        
        // If we already have a panel, show it
        if (AsistanBroWebview.currentPanel) {
            AsistanBroWebview.currentPanel.reveal(column);
            return;
        }
        
        // Otherwise, create a new panel
        const panel = vscode.window.createWebviewPanel(
            'asistanbro',
            'AsistanBro',
            column || vscode.ViewColumn.One,
            {
                enableScripts: true,
                localResourceRoots: [extensionUri]
            }
        );
        
        AsistanBroWebview.currentPanel = panel;
        
        // Set initial content
        panel.webview.html = AsistanBroWebview.getWebviewContent(panel.webview, extensionUri);
        
        // Handle messages from webview
        panel.webview.onDidReceiveMessage(
            message => {
                switch (message.command) {
                    case 'copy':
                        vscode.env.clipboard.writeText(message.text);
                        vscode.window.showInformationMessage('Copied to clipboard!');
                        return;
                }
            },
            null,
            []
        );
        
        // Clean up when panel is closed
        panel.onDidDispose(
            () => {
                AsistanBroWebview.currentPanel = undefined;
            },
            null,
            []
        );
    }
    
    public static updateContent(
        answer: string, 
        cached: boolean, 
        provider?: string, 
        model?: string,
        agentsUsed?: string[],
        agentResponses?: any
    ) {
        if (AsistanBroWebview.currentPanel) {
            const cachedBadge = cached ? '<span class="badge cached">Cached</span>' : '<span class="badge ai">AI Generated</span>';
            
            let providerInfo = '';
            if (agentsUsed && agentsUsed.length > 0) {
                providerInfo = `<div class="info">Agents: ${agentsUsed.map(a => a.replace(/_/g, ' ')).join(', ')}</div>`;
            } else if (provider && model) {
                providerInfo = `<div class="info">Provider: ${provider} | Model: ${model}</div>`;
            }
            
            AsistanBroWebview.currentPanel.webview.html = AsistanBroWebview.getWebviewContent(
                AsistanBroWebview.currentPanel.webview,
                vscode.Uri.file(path.join(__dirname, '..')),
                answer,
                cachedBadge,
                providerInfo,
                agentsUsed,
                agentResponses
            );
        }
    }
    
    private static getWebviewContent(
        webview: vscode.Webview,
        extensionUri: vscode.Uri,
        answer: string = '',
        badge: string = '',
        providerInfo: string = '',
        agentsUsed?: string[],
        agentResponses?: any
    ): string {
        return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AsistanBro</title>
    <style>
        body {
            font-family: var(--vscode-font-family);
            padding: 20px;
            color: var(--vscode-foreground);
            background-color: var(--vscode-editor-background);
        }
        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 1px solid var(--vscode-panel-border);
        }
        .badge {
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: bold;
        }
        .badge.cached {
            background-color: var(--vscode-testing-iconPassed);
            color: white;
        }
        .badge.ai {
            background-color: var(--vscode-button-background);
            color: var(--vscode-button-foreground);
        }
        .info {
            font-size: 12px;
            color: var(--vscode-descriptionForeground);
            margin-top: 5px;
        }
        .content {
            line-height: 1.6;
        }
        .content pre {
            background-color: var(--vscode-textCodeBlock-background);
            padding: 15px;
            border-radius: 5px;
            overflow-x: auto;
            margin: 10px 0;
        }
        .content code {
            font-family: var(--vscode-editor-font-family);
            font-size: var(--vscode-editor-font-size);
        }
        .content p {
            margin: 10px 0;
        }
        .content h1, .content h2, .content h3 {
            margin-top: 20px;
            margin-bottom: 10px;
        }
        .copy-button {
            position: fixed;
            bottom: 20px;
            right: 20px;
            padding: 10px 20px;
            background-color: var(--vscode-button-background);
            color: var(--vscode-button-foreground);
            border: none;
            border-radius: 5px;
            cursor: pointer;
        }
        .copy-button:hover {
            background-color: var(--vscode-button-hoverBackground);
        }
        .empty-state {
            text-align: center;
            padding: 40px;
            color: var(--vscode-descriptionForeground);
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>AsistanBro</h1>
        ${badge}
    </div>
    ${providerInfo}
    <div class="content">
        ${answer ? AsistanBroWebview.markdownToHtml(answer) : '<div class="empty-state">Ask a question to see the response here</div>'}
    </div>
    ${answer ? '<button class="copy-button" onclick="copyToClipboard()">Copy Response</button>' : ''}
    <script>
        const vscode = acquireVsCodeApi();
        
        function copyToClipboard() {
            const content = document.querySelector('.content').innerText;
            vscode.postMessage({
                command: 'copy',
                text: content
            });
        }
        
        // Simple markdown-like rendering
        function renderMarkdown(text) {
            // This is a simplified markdown renderer
            // For production, consider using a proper markdown library
            return text
                .replace(/\\n/g, '<br>')
                // Escape backticks in a TS template literal by using \x60.
                .replace(/\\x60([^\\x60]+)\\x60/g, '<code>$1</code>')
                .replace(/\\*\\*([^*]+)\\*\\*/g, '<strong>$1</strong>')
                .replace(/\\*([^*]+)\\*/g, '<em>$1</em>');
        }
    </script>
</body>
</html>`;
    }
    
    private static markdownToHtml(markdown: string): string {
        // Simple markdown to HTML conversion
        // For production, consider using a proper markdown library like marked
        let html = markdown
            .replace(/\n\n/g, '</p><p>')
            .replace(/\n/g, '<br>')
            .replace(/```(\w+)?\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>')
            .replace(/`([^`]+)`/g, '<code>$1</code>')
            .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
            .replace(/\*([^*]+)\*/g, '<em>$1</em>')
            .replace(/^### (.*$)/gim, '<h3>$1</h3>')
            .replace(/^## (.*$)/gim, '<h2>$1</h2>')
            .replace(/^# (.*$)/gim, '<h1>$1</h1>');
        
        return `<p>${html}</p>`;
    }
}
