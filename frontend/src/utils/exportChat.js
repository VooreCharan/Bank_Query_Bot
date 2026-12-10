// Save a conversation as PDF using the browser's print dialog ("Save as PDF").
// The already-rendered messages are copied into a clean, light, printable page.

const escapeHtml = (s = '') =>
  s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const PRINT_CSS = `
  * { box-sizing: border-box; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Noto Sans', sans-serif;
         color: #14192b; margin: 0; padding: 28px 34px; font-size: 13px; line-height: 1.55; }
  header { display: flex; justify-content: space-between; align-items: flex-end;
           border-bottom: 2px solid #0e8f7a; padding-bottom: 10px; margin-bottom: 18px; }
  header h1 { margin: 0; font-size: 20px; color: #0b2a4a; }
  header h1 span { color: #0e8f7a; }
  header p { margin: 2px 0 0; color: #5b6479; font-size: 11px; }
  .msg { margin: 0 0 14px; padding: 10px 14px; border-radius: 10px; page-break-inside: avoid; }
  .msg.user { background: #eef3ff; border: 1px solid #d6e0fb; margin-left: 60px; }
  .msg.bot { background: #f6f8fa; border: 1px solid #e3e7ee; margin-right: 30px; }
  .who { font-size: 11px; font-weight: 700; color: #5b6479; margin-bottom: 4px; }
  .msg.user .who { color: #3456c7; } .msg.bot .who { color: #0e8f7a; }
  .text p { margin: 0 0 6px; } .text p:last-child { margin-bottom: 0; }
  .text h3 { font-size: 13.5px; margin: 10px 0 4px; color: #0b2a4a; }
  .text ul, .text ol { margin: 4px 0 6px; padding-left: 20px; }
  .text table { border-collapse: collapse; margin: 6px 0; font-size: 12px; }
  .text th, .text td { border: 1px solid #d5dae3; padding: 4px 8px; text-align: left; }
  .text th { background: #eef1f5; }
  .text blockquote { margin: 8px 0; padding: 6px 10px; border-left: 3px solid #d9a521; background: #fff8e6; }
  .text a { color: #3456c7; text-decoration: none; }
  footer { margin-top: 20px; padding-top: 8px; border-top: 1px solid #e3e7ee; color: #8a92a6; font-size: 10px; }
  @page { margin: 14mm; }
`;

/**
 * container: the element holding the rendered .message nodes.
 * Returns false if there is nothing to export.
 */
export const exportChatAsPdf = (container, { bank } = {}) => {
  const nodes = container ? [...container.querySelectorAll('.message')] : [];
  if (!nodes.length) return false;

  const body = nodes.map((node) => {
    const isUser = node.classList.contains('user-message');
    const text = node.querySelector('.message-text');
    const time = node.querySelector('.message-time')?.textContent || '';
    return `<div class="msg ${isUser ? 'user' : 'bot'}">
      <div class="who">${isUser ? 'You' : 'BankMitra'} ${time ? `· ${escapeHtml(time)}` : ''}</div>
      <div class="text">${text ? text.innerHTML : ''}</div>
    </div>`;
  }).join('');

  const now = new Date();
  const title = `BankMitra chat ${now.toISOString().slice(0, 10)}`;
  const html = `<!DOCTYPE html><html><head><meta charset="utf-8"><title>${title}</title>
    <style>${PRINT_CSS}</style></head><body>
    <header><div><h1>Bank<span>Mitra</span></h1><p>Conversation${bank ? ` · ${escapeHtml(bank)}` : ''}</p></div>
    <p>${escapeHtml(now.toLocaleString())}</p></header>
    ${body}
    <footer>Information is for guidance only. Confirm rates, charges and numbers on your bank's official website or app.</footer>
    </body></html>`;

  // A hidden frame avoids pop-up blockers and leaves the app as it is
  const frame = document.createElement('iframe');
  frame.setAttribute('aria-hidden', 'true');
  frame.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0;';
  document.body.appendChild(frame);
  const doc = frame.contentWindow.document;
  doc.open();
  doc.write(html);
  doc.close();

  const cleanup = () => setTimeout(() => frame.remove(), 1000);
  frame.contentWindow.onafterprint = cleanup;
  setTimeout(() => {
    frame.contentWindow.focus();
    frame.contentWindow.print();
    // Safari doesn't always fire afterprint
    setTimeout(cleanup, 60000);
  }, 250);
  return true;
};
