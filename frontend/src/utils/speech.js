// Read answers aloud with the browser's built-in speech (no server, no cost).

export const speechSupported = () =>
  typeof window !== 'undefined' && 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window;

// Pick the language from the script the text is written in, so old chats are read right too
const detectLang = (text) => {
  if (/[ఀ-౿]/.test(text)) return 'te-IN';
  if (/[஀-௿]/.test(text)) return 'ta-IN';
  if (/[ঀ-৿]/.test(text)) return 'bn-IN';
  if (/[ऀ-ॿ]/.test(text)) return 'hi-IN';
  return 'en-IN';
};

// Markdown to plain sentences: no symbols, links read as their text, tables as phrases
export const toSpeakable = (markdown = '') =>
  markdown
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/https?:\/\/\S+/g, ' ')
    .replace(/^\s*\|?\s*:?-{2,}.*$/gm, ' ')
    // Table rows: "| SBI | 1800 1234 |" -> "SBI, 1800 1234."
    .replace(/^\s*\|(.*)\|\s*$/gm, (_, row) =>
      `${row.split('|').map((c) => c.trim()).filter(Boolean).join(', ')}.`)
    .replace(/\|/g, ', ')
    .replace(/^#{1,6}\s*/gm, '')
    .replace(/^\s*>\s*/gm, '')
    .replace(/^\s*[-*+]\s+/gm, '')
    .replace(/[*_`~]/g, '')
    .replace(/<[^>]+>/g, ' ')
    .replace(/[💡📍📞📏✅⚠️❌🏦]/gu, '')
    // Phone numbers digit by digit ("1800 1234" -> "1 8 0 0, 1 2 3 4")
    .replace(/\b(1800|1860)((?:[\s-]?\d){3,8})\b/g, (m) =>
      m.split(/[\s-]+/).map((group) => group.split('').join(' ')).join(', '))
    .replace(/\n{2,}/g, '. ')
    .replace(/\n/g, '. ')
    .replace(/\s*\.\s*(\.\s*)+/g, '. ')
    .replace(/\s+([,.])/g, '$1')
    .replace(/\s{2,}/g, ' ')
    .trim();

// Chrome stops long utterances after ~15s, so speak in sentence-sized chunks
const chunk = (text, max = 220) => {
  const sentences = text.match(/[^.!?।]+[.!?।]*/g) || [text];
  const parts = [];
  let current = '';
  sentences.forEach((s) => {
    if ((current + s).length > max && current) {
      parts.push(current.trim());
      current = '';
    }
    current += s;
  });
  if (current.trim()) parts.push(current.trim());
  return parts;
};

const pickVoice = (lang) => {
  const voices = window.speechSynthesis.getVoices();
  const base = lang.split('-')[0];
  return (
    voices.find((v) => v.lang === lang) ||
    voices.find((v) => v.lang.replace('_', '-').startsWith(`${base}-`)) ||
    (base === 'en' ? voices.find((v) => v.lang.startsWith('en')) : null)
  );
};

export const stopSpeaking = () => {
  if (speechSupported()) window.speechSynthesis.cancel();
};

/** Speak markdown text. Returns false if this browser has no voice for its language. */
export const speak = (markdown, { onEnd } = {}) => {
  if (!speechSupported()) return false;
  const text = toSpeakable(markdown);
  const lang = detectLang(text);
  const voice = pickVoice(lang);
  if (!voice && !lang.startsWith('en') && window.speechSynthesis.getVoices().length) return false;

  window.speechSynthesis.cancel();
  const parts = chunk(text);
  parts.forEach((part, i) => {
    const utterance = new SpeechSynthesisUtterance(part);
    utterance.lang = lang;
    if (voice) utterance.voice = voice;
    utterance.rate = 1;
    if (i === parts.length - 1) {
      utterance.onend = () => onEnd?.();
      utterance.onerror = () => onEnd?.();
    }
    window.speechSynthesis.speak(utterance);
  });
  return true;
};
