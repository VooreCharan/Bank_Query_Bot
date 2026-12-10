import React, { useState } from 'react';
import { motion } from 'framer-motion';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  FaUser, FaRobot, FaExternalLinkAlt, FaArrowRight, FaVolumeUp, FaStop,
  FaRegThumbsUp, FaRegThumbsDown, FaThumbsUp, FaThumbsDown, FaRegCopy, FaCheck,
  FaCalculator, FaBalanceScale, FaShieldAlt, FaPaperclip,
} from 'react-icons/fa';
import { format } from 'date-fns';
import { useNavigate } from 'react-router-dom';
import { speechSupported } from '../../utils/speech';

// Models sometimes put HTML line breaks in answers; markdown can't show them.
// Inside a table row they become "; " (a newline would break the table), elsewhere a newline.
const tidyMarkdown = (text = '') =>
  text
    .split('\n')
    .map((line) =>
      line.trim().startsWith('|')
        ? line.replace(/<br\s*\/?>/gi, '; ')
        : line.replace(/<br\s*\/?>/gi, '\n')
    )
    .join('\n')
    .replace(/<\/?(p|div|span|b|strong|i|em|u)>/gi, '')
    .replace(/\n{3,}/g, '\n\n');

const MARKDOWN_COMPONENTS = {
  a: ({ node, children, ...props }) => (
    <a {...props} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ),
  // Wide tables scroll sideways inside the bubble instead of overflowing it
  table: ({ node, ...props }) => (
    <div className="md-table-wrap">
      <table {...props} />
    </div>
  ),
};

const TOOL_LINKS = {
  emi: { label: 'Open EMI calculator', icon: <FaCalculator /> },
  fd: { label: 'Open FD calculator', icon: <FaCalculator /> },
  rd: { label: 'Open RD calculator', icon: <FaCalculator /> },
  eligibility: { label: 'Check loan eligibility', icon: <FaCalculator /> },
  compare: { label: 'Compare banks side by side', icon: <FaBalanceScale /> },
  scam: { label: 'Check it in Scam checker', icon: <FaShieldAlt /> },
};

const ChatMessage = ({ message, onBankSelect, onSuggestion, onFeedback, speaking, onSpeak }) => {
  const isUser = message.type === 'user';
  const [copied, setCopied] = useState(false);
  const navigate = useNavigate();
  const toolLink = !isUser && !message.streaming && message.tool && TOOL_LINKS[message.tool.name];

  const openTool = () => {
    const { name, params = {} } = message.tool;
    const query = new URLSearchParams({ tab: name });
    Object.entries(params).forEach(([k, v]) => v && query.set(k, v));
    navigate(`/tools?${query}`, { state: { text: name === 'scam' ? message.toolText : undefined, bank: message.bank } });
  };
  // Actions only on finished answers (not while streaming, not on "which bank?" prompts)
  const showActions = !isUser && !message.streaming && !message.bankOptions && message.content;

  const copy = async () => {
    try {
      // Plain text with the original lines and numbers: no markdown symbols
      await navigator.clipboard.writeText(message.content
        .replace(/\*\*|__|`/g, '')
        .replace(/^#{1,6}\s*/gm, '')
        .replace(/^>\s*/gm, '')
        .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '$1 ($2)'));
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch (e) { /* clipboard blocked */ }
  };

  return (
    <motion.div
      className={`message ${isUser ? 'user-message' : 'bot-message'}`}
      initial={{ opacity: 0, y: 30, rotateX: -40, rotateY: isUser ? -12 : 12 }}
      animate={{ opacity: 1, y: 0, rotateX: 0, rotateY: 0 }}
      transition={{ type: 'spring', stiffness: 140, damping: 16 }}
      style={{ transformPerspective: 1000, transformOrigin: isUser ? 'bottom right' : 'bottom left' }}
    >
      <div className="message-avatar">
        {isUser ? <FaUser /> : <FaRobot />}
      </div>
      <div className="message-content">
        <div className="message-header">
          <span className="message-sender">{isUser ? 'You' : 'BankMitra'}</span>
          <span className="message-time">
            {format(new Date(message.timestamp), 'HH:mm')}
          </span>
        </div>
        <div className="message-text">
          {isUser ? (
            <>
              {message.attachment && (
                <span className="msg-attachment"><FaPaperclip /> {message.attachment}</span>
              )}
              <p>{message.content}</p>
            </>
          ) : (
            <ReactMarkdown remarkPlugins={[remarkGfm]} components={MARKDOWN_COMPONENTS}>
              {tidyMarkdown(message.content)}
            </ReactMarkdown>
          )}
          {message.streaming && <span className="stream-cursor" aria-hidden="true" />}
        </div>
        {toolLink && (
          <motion.button
            className="tool-link"
            onClick={openTool}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            whileHover={{ y: -2 }}
            whileTap={{ scale: 0.97 }}
          >
            {toolLink.icon} {toolLink.label} <FaArrowRight />
          </motion.button>
        )}
        {showActions && (
          <div className="message-actions">
            {speechSupported() && (
              <button
                className={`msg-action ${speaking ? 'active' : ''}`}
                onClick={() => onSpeak?.(message)}
                aria-label={speaking ? 'Stop reading' : 'Read aloud'}
                title={speaking ? 'Stop reading' : 'Read aloud'}
              >
                {speaking ? <FaStop /> : <FaVolumeUp />}
              </button>
            )}
            <button className="msg-action" onClick={copy} aria-label="Copy answer" title={copied ? 'Copied' : 'Copy'}>
              {copied ? <FaCheck /> : <FaRegCopy />}
            </button>
            {message.messageId && (
              <>
                <button
                  className={`msg-action ${message.feedback === 1 ? 'active good' : ''}`}
                  onClick={() => onFeedback?.(message, message.feedback === 1 ? 0 : 1)}
                  aria-label="Helpful"
                  aria-pressed={message.feedback === 1}
                  title="Helpful"
                >
                  {message.feedback === 1 ? <FaThumbsUp /> : <FaRegThumbsUp />}
                </button>
                <button
                  className={`msg-action ${message.feedback === -1 ? 'active bad' : ''}`}
                  onClick={() => onFeedback?.(message, message.feedback === -1 ? 0 : -1)}
                  aria-label="Not helpful"
                  aria-pressed={message.feedback === -1}
                  title="Not helpful"
                >
                  {message.feedback === -1 ? <FaThumbsDown /> : <FaRegThumbsDown />}
                </button>
              </>
            )}
          </div>
        )}
        {message.bankOptions && message.bankOptions.length > 0 && (
          <div className="bank-options">
            {message.bankOptions.map((bank) => (
              <motion.button
                key={bank}
                className="bank-option-chip"
                onClick={() => onBankSelect && onBankSelect(bank)}
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
              >
                {bank}
              </motion.button>
            ))}
          </div>
        )}
        {message.sources && message.sources.length > 0 && (
          <div className="message-sources">
            <p className="sources-title">Sources:</p>
            <div className="sources-list">
              {message.sources.slice(0, 3).map((source, index) => (
                <motion.a
                  key={index}
                  href={source.link}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="source-link"
                  whileHover={{ scale: 1.02 }}
                >
                  <FaExternalLinkAlt size={12} />
                  <span>{source.title}</span>
                </motion.a>
              ))}
            </div>
          </div>
        )}
        {message.followUps && message.followUps.length > 0 && (
          <div className="follow-ups">
            {message.followUps.map((q, i) => (
              <motion.button
                key={q}
                className="follow-up-chip"
                onClick={() => onSuggestion && onSuggestion(q)}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.15 + i * 0.07 }}
                whileHover={{ y: -2 }}
                whileTap={{ scale: 0.97 }}
              >
                <span>{q}</span>
                <FaArrowRight />
              </motion.button>
            ))}
          </div>
        )}
      </div>
    </motion.div>
  );
};

export default ChatMessage;
