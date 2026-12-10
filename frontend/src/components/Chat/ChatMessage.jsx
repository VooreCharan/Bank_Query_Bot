import React from 'react';
import { motion } from 'framer-motion';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { FaUser, FaRobot, FaExternalLinkAlt, FaArrowRight } from 'react-icons/fa';
import { format } from 'date-fns';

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

const ChatMessage = ({ message, onBankSelect, onSuggestion }) => {
  const isUser = message.type === 'user';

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
          <span className="message-sender">{isUser ? 'You' : 'Assistant'}</span>
          <span className="message-time">
            {format(new Date(message.timestamp), 'HH:mm')}
          </span>
        </div>
        <div className="message-text">
          {isUser ? (
            <p>{message.content}</p>
          ) : (
            <ReactMarkdown remarkPlugins={[remarkGfm]} components={MARKDOWN_COMPONENTS}>
              {tidyMarkdown(message.content)}
            </ReactMarkdown>
          )}
        </div>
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
