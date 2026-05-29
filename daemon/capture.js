/**
 * Archive Lens — WhatsApp Web Capture Client
 * 
 * Connects to WhatsApp Web using Puppeteer, displays a QR code in the terminal,
 * downloads recent chats, messages, and media files, and exports them to `./whatsapp_export.json`.
 */

const { Client, LocalAuth } = require('whatsapp-web.js');
const qrcode = require('qrcode-terminal');
const fs = require('fs');
const path = require('path');
const os = require('os');
const { execSync } = require('child_process');

const MEDIA_DIR = path.join(__dirname, '../media');
const EXPORT_FILE = path.join(__dirname, '../whatsapp_export.json');

// Load .env variables manually to avoid adding extra dependencies
try {
    const envPath = path.join(__dirname, '../.env');
    if (fs.existsSync(envPath)) {
        const envContent = fs.readFileSync(envPath, 'utf8');
        envContent.split('\n').forEach(line => {
            const match = line.match(/^\s*([\w.-]+)\s*=\s*(.*)?\s*$/);
            if (match) {
                const key = match[1];
                let value = match[2] || '';
                if (value.startsWith('"') && value.endsWith('"')) value = value.slice(1, -1);
                if (value.startsWith("'") && value.endsWith("'")) value = value.slice(1, -1);
                process.env[key] = value.trim();
            }
        });
    }
} catch (e) {
    console.warn('Warning: Failed to load .env file:', e.message);
}

// Ensure media directory exists
if (!fs.existsSync(MEDIA_DIR)) {
    fs.mkdirSync(MEDIA_DIR, { recursive: true });
}

// Clean up any orphaned browser processes holding the session lock
try {
    const platform = os.platform();
    const sessionPath = path.join(__dirname, '../.wwebjs_auth/session');
    const myPid = process.pid;
    
    if (platform === 'darwin' || platform === 'linux') {
        // Kill other Node capture client processes (excluding ourselves)
        try {
            execSync(`ps -e -o pid,command | grep "[c]apture.js" | grep -v "${myPid}" | awk '{print $1}' | xargs kill -9 2>/dev/null || true`);
            console.log('Cleaned up other capture client processes.');
        } catch (err) {
            // Ignore
        }

        // Kill browser processes holding the session lock
        try {
            // pkill exits with 1 if no processes match, which is normal and not an error
            execSync(`pkill -f "${sessionPath}"`);
            console.log('Cleaned up existing browser processes.');
        } catch (err) {
            if (err.status !== 1) {
                console.warn('Warning during browser process cleanup:', err.message);
            }
        }
    } else if (platform === 'win32') {
        // Kill other Node capture client processes on Windows
        try {
            execSync(`powershell "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*capture.js*' -and $_.ProcessId -ne ${myPid} } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"`);
            console.log('Cleaned up other Windows capture client processes.');
        } catch (err) {
            // Ignore
        }

        try {
            const winSessionPath = sessionPath.replace(/\\/g, '\\\\');
            execSync(`powershell "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*${winSessionPath}*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"`);
            console.log('Cleaned up existing Windows browser processes.');
        } catch (err) {
            console.warn('Warning during Windows browser process cleanup:', err.message);
        }
    }
    
    // Also remove the SingletonLock symlink/file if it remains
    const lockPath = path.join(sessionPath, 'SingletonLock');
    if (fs.existsSync(lockPath)) {
        try {
            fs.unlinkSync(lockPath);
        } catch (err) {
            // Ignore
        }
    }
    
    // Clear stale QR code files
    cleanupQRFile();
    
    // Clear corrupt cache directories that might cause Chrome to hang on load
    const defaultPath = path.join(sessionPath, 'Default');
    const dirsToClear = ['Cache', 'Code Cache', 'GPUCache'];
    for (const dir of dirsToClear) {
        const dirPath = path.join(defaultPath, dir);
        if (fs.existsSync(dirPath)) {
            try {
                fs.rmSync(dirPath, { recursive: true, force: true });
                console.log(`Cleared cached directory: ${dir}`);
            } catch (err) {
                // Ignore
            }
        }
    }
} catch (e) {
    console.warn('Failed to clean up orphaned browser processes:', e.message);
}

console.log('Initializing WhatsApp Web client...');
const client = new Client({
    authStrategy: new LocalAuth({
        dataPath: path.join(__dirname, '../.wwebjs_auth')
    }),
    puppeteer: {
        headless: true,
        args: ['--no-sandbox', '--disable-setuid-sandbox']
    }
});

let authTimeout;
const isInteractive = process.stdout.isTTY || process.argv.includes('--interactive') || process.env.INTERACTIVE === 'true';
if (!isInteractive) {
    console.log('Running in non-interactive mode. Setting authentication timeout (90s)...');
    authTimeout = setTimeout(() => {
        console.error('Authentication timeout: Client did not become ready within 90 seconds.');
        // Force exit after 5 seconds if client.destroy hangs
        setTimeout(() => {
            console.error('Force exiting after destroy timeout.');
            process.exit(1);
        }, 5000);
        
        client.destroy().then(() => {
            process.exit(1);
        }).catch(() => {
            process.exit(1);
        });
    }, 90000);
}

client.on('qr', (qr) => {
    console.log('\n--- SCAN THIS QR CODE WITH YOUR WHATSAPP MOBILE APP ---');
    qrcode.generate(qr, { small: true });
    console.log('-------------------------------------------------------\n');
    
    // Write QR code string to file for the web UI
    try {
        const qrPath = path.join(__dirname, '../qr_code.txt');
        fs.writeFileSync(qrPath, qr);
    } catch (e) {
        console.error('Failed to write qr_code.txt:', e.message);
    }
    
    if (!isInteractive) {
        if (authTimeout) clearTimeout(authTimeout);
        console.log('QR code generated in non-interactive mode. Setting scan timeout (180s)...');
        authTimeout = setTimeout(() => {
            console.error('Scan timeout: QR code was not scanned within 180 seconds.');
            cleanupQRFile();
            // Force exit after 5 seconds if client.destroy hangs
            setTimeout(() => {
                console.error('Force exiting after destroy timeout.');
                process.exit(1);
            }, 5000);
            
            client.destroy().then(() => {
                process.exit(1);
            }).catch(() => {
                process.exit(1);
            });
        }, 180000);
    }
});

client.on('ready', async () => {
    if (authTimeout) clearTimeout(authTimeout);
    cleanupQRFile();
    console.log('WhatsApp Web client is ready! Fetching messages...');
    try {
        await startExport();
    } catch (err) {
        console.error('Error during export:', err);
    } finally {
        console.log('Logging out and shutting down client...');
        await client.destroy();
        console.log('Done!');
    }
});

client.on('auth_failure', (msg) => {
    if (authTimeout) clearTimeout(authTimeout);
    cleanupQRFile();
    console.error('Authentication failure:', msg);
});

client.on('disconnected', (reason) => {
    if (authTimeout) clearTimeout(authTimeout);
    cleanupQRFile();
    console.log('Client was logged out:', reason);
});

client.initialize();

async function startExport() {
    console.log('Retrieving recent chats...');
    const chats = await client.getChats();
    console.log(`Found ${chats.length} active chats.`);

    // Load high water mark from daemon_state.json if it exists
    let highWaterMark = 0;
    if (process.env.IGNORE_HWM !== 'true') {
        try {
            const statePath = path.join(__dirname, '../daemon_state.json');
            if (fs.existsSync(statePath)) {
                const state = JSON.parse(fs.readFileSync(statePath, 'utf8'));
                if (state.high_water_mark) {
                    highWaterMark = new Date(state.high_water_mark).getTime() / 1000;
                    console.log(`Using high-water mark: ${state.high_water_mark} (${highWaterMark})`);
                }
            }
        } catch (e) {
            console.warn('Warning: Failed to load daemon_state.json for high water mark:', e.message);
        }
    } else {
        console.log('Ignoring high-water mark as requested.');
    }

    // Sort chats by timestamp descending (most recent first)
    chats.sort((a, b) => (b.timestamp || 0) - (a.timestamp || 0));

    // Limit chats to prevent Puppeteer memory exhaustion / context destruction
    const maxChats = parseInt(process.env.MAX_CHATS) || 100;
    const activeChats = chats.slice(0, maxChats);
    console.log(`Exporting messages from top ${activeChats.length} most active chats...`);

    const exportedChats = [];

    for (let i = 0; i < activeChats.length; i++) {
        const chat = activeChats[i];
        const displayName = chat.name || chat.id._serialized;
        console.log(`[${i + 1}/${activeChats.length}] Processing chat: ${displayName} (${chat.isGroup ? 'Group' : 'Individual'})`);
        
        try {
            let messages = [];
            let currentLimit = 100;
            const maxLimit = parseInt(process.env.SYNC_LIMIT) || 1000; // Max messages to fetch per chat in one run

            while (currentLimit <= maxLimit) {
                messages = await chat.fetchMessages({ limit: currentLimit });
                
                if (messages.length < currentLimit) {
                    // Reached the very beginning of the chat
                    break;
                }
                
                const oldestMsg = messages[0];
                if (oldestMsg && oldestMsg.timestamp <= highWaterMark) {
                    // We've fetched enough to cover the un-synced delta
                    break;
                }
                
                currentLimit += 100;
            }

            // Filter out messages that are older or equal to high water mark
            if (highWaterMark > 0) {
                messages = messages.filter(msg => msg.timestamp > highWaterMark);
            }

            if (messages.length === 0) {
                continue; // Skip if no new messages to export
            }
            
            console.log(`  -> Exporting ${messages.length} new message(s)`);

            const exportedMessages = [];

            for (const msg of messages) {
                // Determine sender name
                let sender = 'Unknown';
                if (msg.fromMe) {
                    sender = 'You';
                } else if (chat.isGroup) {
                    // Try to get sender push name or fallback to number
                    const contact = await msg.getContact();
                    sender = contact.pushname || contact.name || msg.author || 'Group Member';
                } else {
                    sender = displayName;
                }

                const msgType = msg.type; // 'chat', 'image', 'audio', 'ptt', 'document', etc.
                const timestamp = new Date(msg.timestamp * 1000).toISOString();
                
                const exportMsg = {
                    type: msgType === 'chat' ? 'text' : msgType,
                    sender: sender,
                    body: msg.body,
                    timestamp: timestamp
                };

                // Download media for media messages
                if (msg.hasMedia && ['image', 'audio', 'ptt', 'document'].includes(msgType)) {
                    try {
                        const media = await downloadMediaWithTimeout(msg, 30000);
                        if (media) {
                            // Determine file suffix
                            let ext = '';
                            if (media.mimetype) {
                                const parts = media.mimetype.split('/');
                                if (parts.length > 1) {
                                    ext = parts[1].split(';')[0];
                                }
                            }
                            
                            // Fallback extensions
                            if (msgType === 'image' && !ext) ext = 'jpg';
                            if ((msgType === 'audio' || msgType === 'ptt') && !ext) ext = 'opus';
                            if (msgType === 'document' && !ext) ext = 'bin';
                            
                            // Clean up extension names (e.g. jpeg -> jpg, plain -> txt)
                            if (ext === 'jpeg') ext = 'jpg';
                            if (ext === 'plain') ext = 'txt';
                            
                            const filename = `${msg.id.id}.${ext}`;
                            const localPath = path.join(MEDIA_DIR, filename);
                            
                            fs.writeFileSync(localPath, Buffer.from(media.data, 'base64'));
                            
                            exportMsg.media_path = path.relative(path.join(__dirname, '..'), localPath);
                            if (msg.body) {
                                exportMsg.caption = msg.body;
                            }
                            console.log(`  -> Saved media: ${filename}`);
                        }
                    } catch (mediaErr) {
                        console.warn(`  [Warning] Failed to download media for msg ${msg.id.id}:`, mediaErr.message);
                    }
                }

                exportedMessages.push(exportMsg);
            }

            exportedChats.push({
                name: displayName,
                type: chat.isGroup ? 'group' : 'individual',
                messages: exportedMessages
            });
        } catch (chatErr) {
            console.error(`  [Error] Failed to export chat ${displayName}:`, chatErr.message || chatErr);
        }

        // Small delay to prevent Puppeteer execution context crashes / memory lockups
        await new Promise(resolve => setTimeout(resolve, 250));
    }

    const exportData = {
        exported_at: new Date().toISOString(),
        chats: exportedChats
    };

    fs.writeFileSync(EXPORT_FILE, JSON.stringify(exportData, null, 2));
    console.log(`\nSuccessfully exported data to: ${EXPORT_FILE}`);
}

async function downloadMediaWithTimeout(msg, timeoutMs = 30000) {
    let timeoutId;
    const timeoutPromise = new Promise((_, reject) => {
        timeoutId = setTimeout(() => {
            reject(new Error(`Timeout of ${timeoutMs}ms exceeded`));
        }, timeoutMs);
    });
    try {
        const media = await Promise.race([
            msg.downloadMedia(),
            timeoutPromise
        ]);
        clearTimeout(timeoutId);
        return media;
    } catch (err) {
        clearTimeout(timeoutId);
        throw err;
    }
}

function cleanupQRFile() {
    try {
        const qrPath = path.join(__dirname, '../qr_code.txt');
        if (fs.existsSync(qrPath)) {
            fs.unlinkSync(qrPath);
        }
    } catch (e) {
        console.error('Failed to delete qr_code.txt:', e.message);
    }
}
