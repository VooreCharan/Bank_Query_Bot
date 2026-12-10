import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  FaPaperPlane,
  FaPlus,
  FaMapMarkerAlt,
  FaWallet,
  FaPiggyBank,
  FaMapMarkedAlt,
  FaHandHoldingUsd,
  FaKey,
  FaArrowRight,
  FaHistory,
  FaFileDownload,
  FaPaperclip,
  FaTimes,
  FaFileAlt,
} from 'react-icons/fa';
import { toast } from 'react-toastify';
import { chatAPI, toolsAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import ChatHistory from './ChatHistory';
import ChatMessage from './ChatMessage';
import VoiceInput from './VoiceInput';
import BankSelector from './BankSelector';
import LocationSearch from './LocationSearch';
import TiltCard from '../UI/TiltCard';
import { speak, stopSpeaking } from '../../utils/speech';
import { exportChatAsPdf } from '../../utils/exportChat';
import '../../styles/Chat.css';

// Chat ids are made in the browser; the server saves a chat on its first answered message
const newChatId = () =>
  (window.crypto?.randomUUID ? window.crypto.randomUUID()
    : `${Date.now().toString(16)}-${Math.random().toString(16).slice(2)}`);

// While streaming, hide the trailing "FOLLOW_UPS: ..." line (it becomes the suggestion chips)
const visibleStreamText = (raw) => {
  let text = raw.split(/(?:^|\n)\s*\**FOLLOW[_ -]?UPS\**\s*:/i)[0];
  const lastLine = text.slice(text.lastIndexOf('\n') + 1).replace(/^[\s*]+/, '');
  if (lastLine && 'FOLLOW_UPS'.startsWith(lastLine.toUpperCase())) {
    text = text.slice(0, text.length - lastLine.length);
  }
  return text.replace(/\s+$/, '');
};

const DOC_PROMPTS = [
  'Summarise this document',
  'List all charges and fees',
  'Important dates and deadlines',
  'Anything I should be careful about?',
];

// Only the latest reply keeps its bank buttons and suggested questions
const clearChips = (list) =>
  list.map((m) => (m.bankOptions || m.followUps?.length ? { ...m, bankOptions: null, followUps: [] } : m));

const ChatInterface = () => {
  const { user } = useAuth();
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState(newChatId);
  const [historyKey, setHistoryKey] = useState(0);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [loadingChat, setLoadingChat] = useState(false);
  const [selectedBank, setSelectedBank] = useState('');
  const [language, setLanguage] = useState('en');
  const [showLocationSearch, setShowLocationSearch] = useState(false);
  // Question asked before a bank was chosen; answered once one is picked
  const [pendingQuestion, setPendingQuestion] = useState(null);
  // Browser location, requested only when the user asks for nearby branches/ATMs
  const [userCoords, setUserCoords] = useState(null);
  const messagesEndRef = useRef(null);
  const messagesRef = useRef(null);
  // Id of the message being read aloud
  const [speakingId, setSpeakingId] = useState(null);
  // Uploaded document that questions are answered from
  const [activeDoc, setActiveDoc] = useState(null);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef(null);

  // Stop reading aloud when leaving the chat page
  useEffect(() => () => stopSpeaking(), []);

  // Signing in or out switches account: start from a fresh chat
  const accountId = user?.public_id;
  const firstAccount = useRef(accountId);
  useEffect(() => {
    if (firstAccount.current === accountId) return;
    firstAccount.current = accountId;
    startNewChat();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [accountId]);

  useEffect(() => {
    // Nothing to scroll to on the welcome screen; keep the hero at the top
    if (messages.length) scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    // Scroll only the message list (scrollIntoView would also scroll the page)
    const list = messagesEndRef.current?.parentElement;
    if (list) list.scrollTo({ top: list.scrollHeight, behavior: 'smooth' });
  };

  const startNewChat = () => {
    stopSpeaking();
    setSpeakingId(null);
    setActiveDoc(null);
    setMessages([]);
    setPendingQuestion(null);
    setInputMessage('');
    setSessionId(newChatId());
    setHistoryOpen(false);
  };

  const openChat = async (session) => {
    setHistoryOpen(false);
    if (session.session_id === sessionId && messages.length) return;
    stopSpeaking();
    setSpeakingId(null);
    setLoadingChat(true);
    try {
      const response = await chatAPI.getMessages(session.session_id);
      setSessionId(response.data.session_id);
      setPendingQuestion(null);
      if (response.data.bank_name) setSelectedBank(response.data.bank_name);
      setMessages(
        response.data.messages.map((m) => ({
          id: `h-${m.id}`,
          type: m.role === 'user' ? 'user' : 'bot',
          content: m.content,
          sources: m.sources,
          messageId: m.role === 'user' ? null : m.id,
          feedback: m.feedback,
          timestamp: new Date(m.created_at),
        }))
      );
    } catch (error) {
      toast.error('Could not open that chat');
    } finally {
      setLoadingChat(false);
    }
  };

  const handleChatDeleted = (id) => {
    if (id === sessionId) startNewChat();
  };

  const handleSendMessage = async (
    message = inputMessage,
    { bank = selectedBank, echo = true, coords = userCoords } = {}
  ) => {
    if (!message.trim()) return;

    if (echo) {
      const userMessage = {
        id: Date.now(),
        type: 'user',
        attachment: activeDoc?.filename,
        content: message,
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, userMessage]);
      setInputMessage('');
    }
    setLoading(true);

    const payload = {
      message,
      session_id: sessionId,
      bank_name: bank,
      language,
      ...(coords ? { location: coords } : {}),
      ...(activeDoc ? { document_id: activeDoc.id } : {}),
      // Typed reply to "which bank?" (e.g. "SBI"): lets the server answer the original question
      ...(echo && pendingQuestion ? { pending_question: pendingQuestion } : {}),
    };
    const botId = `b-${Date.now()}`;
    let raw = '';
    let started = false;

    // Show the answer as it is written
    const showPiece = (piece) => {
      raw += piece;
      const text = visibleStreamText(raw);
      if (!started) {
        if (!text.trim()) return;
        started = true;
        setMessages((prev) => [
          ...clearChips(prev),
          { id: botId, type: 'bot', content: text, streaming: true, timestamp: new Date() },
        ]);
      } else {
        setMessages((prev) => prev.map((m) => (m.id === botId ? { ...m, content: text } : m)));
      }
    };

    try {
      let data;
      try {
        data = await chatAPI.streamMessage(payload, { onDelta: showPiece });
      } catch (err) {
        // A real HTTP error, or the answer broke off midway: report it.
        // Otherwise streaming isn't available here (old proxy/browser): ask the normal way.
        if (err.response || started) throw err;
        data = (await chatAPI.sendMessage(payload)).data;
      }

      const botMessage = {
        id: botId,
        type: 'bot',
        content: data.response,
        sources: data.sources,
        bankOptions: data.needs_bank ? data.banks : null,
        followUps: data.follow_ups || [],
        messageId: data.message_id || null,
        feedback: null,
        tool: data.tool || null,
        toolText: message,
        bank: bank && bank !== 'All Banks (General)' ? bank : undefined,
        streaming: false,
        timestamp: new Date(),
      };

      setMessages((prev) => (started
        ? prev.map((m) => (m.id === botId ? botMessage : m))
        : [...clearChips(prev), botMessage]));
      // The user named a bank in their message: switch the selector to it
      if (data.detected_bank) {
        setSelectedBank(data.detected_bank);
        bank = data.detected_bank;
      }
      setPendingQuestion(data.needs_bank ? (data.pending_question || message) : null);
      if (data.session_id) setSessionId(data.session_id);
      // A saved exchange: refresh the history list
      if (!data.needs_bank && !data.needs_location) {
        setHistoryKey((k) => k + 1);
      }

      // Bot needs the user's location: ask the browser, then ask again with it
      if (data.needs_location) {
        requestLocationAndRetry(message, bank);
      }
    } catch (error) {
      if (started) {
        setMessages((prev) => prev.map((m) => (m.id === botId ? { ...m, streaming: false } : m)));
      }
      if (activeDoc && error.response?.status === 404) setActiveDoc(null);
      toast.error(error.response?.status === 429
        ? (error.response.data?.error || 'Too many messages. Please wait a moment.')
        : started ? 'The answer was cut off. Please try again.' : 'Failed to send message');
      console.error('Error sending message:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleFeedback = async (message, value) => {
    const previous = message.feedback ?? null;
    const set = (feedback) => setMessages((prev) =>
      prev.map((m) => (m.id === message.id ? { ...m, feedback } : m)));
    set(value || null);
    try {
      await chatAPI.sendFeedback(message.messageId, value);
      if (value === 1) toast.success('Thanks for the feedback!', { autoClose: 1500 });
      if (value === -1) toast.info('Thanks. We\'ll use this to improve answers.', { autoClose: 2000 });
    } catch (e) {
      set(previous);
      toast.error('Could not save your feedback');
    }
  };

  const handleSpeak = (message) => {
    if (speakingId === message.id) {
      stopSpeaking();
      setSpeakingId(null);
      return;
    }
    const ok = speak(message.content, { onEnd: () => setSpeakingId((id) => (id === message.id ? null : id)) });
    if (ok) setSpeakingId(message.id);
    else toast.info('Your device has no voice for this language. Try English, or install the language in your device settings.');
  };

  const handleFile = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      toast.error('That file is over 5 MB. Please upload a smaller one.');
      return;
    }
    setUploading(true);
    try {
      const response = await toolsAPI.uploadDocument(file);
      setActiveDoc(response.data);
      toast.success(`"${response.data.filename}" is ready. Ask anything about it.`);
    } catch (err) {
      toast.error(err.response?.data?.error || 'Could not read that file.');
    } finally {
      setUploading(false);
    }
  };

  const removeDoc = () => {
    if (activeDoc) toolsAPI.deleteDocument(activeDoc.id).catch(() => {});
    setActiveDoc(null);
  };

  const handleExport = () => {
    if (!exportChatAsPdf(messagesRef.current, { bank: selectedBank })) {
      toast.info('Nothing to export yet. Ask a question first.');
    }
  };

  const requestLocationAndRetry = (question, bank) => {
    if (!navigator.geolocation) {
      toast.error('Location is not supported by your browser. Please type your area instead.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const coords = {
          lat: position.coords.latitude,
          lon: position.coords.longitude,
        };
        setUserCoords(coords);
        handleSendMessage(question, { bank, echo: false, coords });
      },
      () => {
        toast.info('Location access was not allowed. Tell me your area instead, e.g. "ATM near Abids, Hyderabad".');
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 300000 }
    );
  };

  const handleBankChoice = (bank) => {
    setSelectedBank(bank);
    if (pendingQuestion && bank) {
      const question = pendingQuestion;
      setPendingQuestion(null);
      setMessages((prev) => prev.map((m) => (m.bankOptions ? { ...m, bankOptions: null } : m)));
      handleSendMessage(question, { bank, echo: false });
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const handleVoiceInput = (transcript) => {
    setInputMessage(transcript);
  };

  const handleLocationSelect = (bank) => {
    const locationMessage = `📍 **${bank.name}** (${bank.type})\n\n` +
      `**Address:** ${bank.address}\n` +
      `**Distance:** ${bank.distance_km} km away\n` +
      (bank.phone ? `**Phone:** ${bank.phone}\n` : '') +
      (bank.opening_hours ? `**Hours:** ${bank.opening_hours}\n` : '') +
      `\n[Get directions](${bank.maps_url})`;

    const botMessage = {
      id: Date.now(),
      type: 'bot',
      content: locationMessage,
      sources: [],
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, botMessage]);
    setShowLocationSearch(false);
    toast.success('Location added to chat');
  };


  const quickQuestions = [
    { text: 'How to check bank balance?', icon: <FaWallet /> },
    { text: 'How to open a savings account?', icon: <FaPiggyBank /> },
    { text: 'Find bank branches near me', icon: <FaMapMarkedAlt /> },
    { text: 'How to apply for a personal loan?', icon: <FaHandHoldingUsd /> },
    { text: 'Reset internet banking password', icon: <FaKey /> },
  ];

  return (
    <div className="chat-interface">
      <ChatHistory
        activeId={sessionId}
        refreshKey={historyKey}
        onSelect={openChat}
        onNewChat={startNewChat}
        onDeleted={handleChatDeleted}
        open={historyOpen}
        onClose={() => setHistoryOpen(false)}
      />
      <div className="chat-main">
      <div className="chat-header">
        <button
          className="history-toggle"
          onClick={() => setHistoryOpen(true)}
          aria-label="Show chat history"
          title="Chat history"
        >
          <FaHistory />
        </button>
        <BankSelector
          selectedBank={selectedBank}
          onBankSelect={handleBankChoice}
        />
        <div className="chat-actions">
          <motion.button
            className="location-btn"
            onClick={() => setShowLocationSearch(true)}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            title="Find nearby banks and ATMs"
          >
            <FaMapMarkerAlt /> <span>Find Locations</span>
          </motion.button>
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="language-selector"
          >
            <option value="en">English</option>
            <option value="hi">हिंदी</option>
            <option value="te">తెలుగు</option>
            <option value="ta">தமிழ்</option>
            <option value="bn">বাংলা</option>
            <option value="mr">मराठी</option>
          </select>
          <motion.button
            className="export-btn"
            onClick={handleExport}
            disabled={!messages.length}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            title="Save this chat as PDF"
            aria-label="Save this chat as PDF"
          >
            <FaFileDownload />
          </motion.button>
          <motion.button
            className="clear-chat-btn"
            onClick={startNewChat}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            title="Start a new chat"
          >
            <FaPlus /> <span>New chat</span>
          </motion.button>
        </div>
      </div>

      <div className="chat-messages" ref={messagesRef}>
        <AnimatePresence>
          {loadingChat && (
            <motion.div key="loading-chat" className="chat-loading"
              initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              <span className="auth-spinner" /> Opening chat…
            </motion.div>
          )}

          {messages.length === 0 && !loadingChat && (
            <motion.div
              className="welcome-message"
              initial={{ opacity: 0, y: 30, rotateX: 12 }}
              animate={{ opacity: 1, y: 0, rotateX: 0 }}
              exit={{ opacity: 0, y: -20, rotateX: -10 }}
              transition={{ type: 'spring', stiffness: 100, damping: 18 }}
            >
              <h2 className="welcome-title">
                Your banking <span className="gradient-text">Mitra.</span>
              </h2>
              <p className="welcome-subtitle">
                Ask in English, हिंदी, తెలుగు or தமிழ் about accounts, loans, cards and UPI, or find your
                bank&apos;s nearest branch and ATM.
              </p>
              <div className="quick-questions">
                {quickQuestions.map((question, index) => (
                  <motion.div
                    key={question.text}
                    initial={{ opacity: 0, y: 40, rotateX: 30 }}
                    animate={{ opacity: 1, y: 0, rotateX: 0 }}
                    transition={{ delay: 0.25 + index * 0.08, type: 'spring', stiffness: 120, damping: 14 }}
                  >
                    <TiltCard
                      as="button"
                      className="quick-question-btn"
                      onClick={() => handleSendMessage(question.text)}
                      whileTap={{ scale: 0.96 }}
                    >
                      <span className="quick-icon">{question.icon}</span>
                      <span className="quick-text">{question.text}</span>
                      <FaArrowRight className="quick-arrow" />
                    </TiltCard>
                  </motion.div>
                ))}
              </div>
            </motion.div>
          )}

          {messages.map((message) => (
            <ChatMessage
              key={message.id}
              message={message}
              onBankSelect={handleBankChoice}
              onSuggestion={(q) => !loading && handleSendMessage(q)}
              onFeedback={handleFeedback}
              speaking={speakingId === message.id}
              onSpeak={handleSpeak}
            />
          ))}
        </AnimatePresence>

        {loading && !messages.some((m) => m.streaming) && (
          <motion.div
            className="typing-indicator"
            initial={{ opacity: 0, y: 10, rotateX: -30 }}
            animate={{ opacity: 1, y: 0, rotateX: 0 }}
          >
            <span></span>
            <span></span>
            <span></span>
          </motion.div>
        )}

        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input-container">
        <AnimatePresence>
          {activeDoc && (
            <motion.div
              className="doc-bar"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 10 }}
            >
              <div className="doc-chip">
                <FaFileAlt />
                <span className="doc-name" title={activeDoc.filename}>{activeDoc.filename}</span>
                {activeDoc.pages ? <span className="doc-meta">{activeDoc.pages} page{activeDoc.pages > 1 ? 's' : ''}</span> : null}
                <button onClick={removeDoc} aria-label="Remove document" title="Remove document"><FaTimes /></button>
              </div>
              <div className="doc-prompts">
                {DOC_PROMPTS.map((q) => (
                  <button key={q} disabled={loading} onClick={() => handleSendMessage(q)}>{q}</button>
                ))}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
        <div className="chat-input-wrapper">
          <textarea
            value={inputMessage}
            onChange={(e) => setInputMessage(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder={activeDoc ? 'Ask about your document…' : 'Ask BankMitra anything…'}
            className="chat-input"
            rows="1"
          />
          <div className="input-actions">
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.txt,application/pdf,text/plain"
              onChange={handleFile}
              hidden
            />
            <button
              className={`attach-btn ${uploading ? 'busy' : ''}`}
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading}
              aria-label="Attach a PDF or text document"
              title="Attach a bank statement, loan letter or policy (PDF, up to 5 MB)"
            >
              {uploading ? <span className="auth-spinner" /> : <FaPaperclip />}
            </button>
            <VoiceInput onTranscript={handleVoiceInput} language={language} />
            <motion.button
              className="send-button"
              onClick={() => handleSendMessage()}
              disabled={loading || !inputMessage.trim()}
              whileHover={{ scale: 1.08, rotate: -8 }}
              whileTap={{ scale: 0.9 }}
              title="Send"
            >
              <FaPaperPlane />
            </motion.button>
          </div>
        </div>
      </div>
      </div>

      {/* Location Search Modal */}
      <AnimatePresence>
        {showLocationSearch && (
          <LocationSearch
            onClose={() => setShowLocationSearch(false)}
            onLocationSelect={handleLocationSelect}
          />
        )}
      </AnimatePresence>
    </div>
  );
};

export default ChatInterface;
