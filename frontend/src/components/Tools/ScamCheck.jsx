import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { FaShieldAlt, FaExclamationTriangle, FaCheckCircle, FaPhoneAlt } from 'react-icons/fa';
import { toast } from 'react-toastify';
import { toolsAPI } from '../../services/api';

const EXAMPLES = [
  'Dear customer, your SBI YONO account will be blocked today. Update PAN now: http://sbi-yono-kyc.in',
  'Hi, I am from HDFC bank. To stop the wrong debit please share the OTP you just received.',
  'Congratulations! You won ₹25,00,000 in KBC lucky draw. Call 9876543210 to claim.',
];

const RISK = {
  high: { icon: <FaExclamationTriangle />, title: 'Likely a scam' },
  medium: { icon: <FaExclamationTriangle />, title: 'Suspicious' },
  low: { icon: <FaCheckCircle />, title: 'No clear scam signs' },
};

// Allow **bold** in the safety steps
const bold = (text) => text.split(/\*\*(.+?)\*\*/g).map((part, i) => (i % 2 ? <b key={i}>{part}</b> : part));

const ScamCheck = ({ initialText = '' }) => {
  const [text, setText] = useState(initialText);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const run = async () => {
    setLoading(true);
    setResult(null);
    try {
      const response = await toolsAPI.scamCheck({ text });
      setResult(response.data);
    } catch (e) {
      toast.error(e.response?.data?.error || 'Could not check that right now.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="scam">
      <label className="tool-step" htmlFor="scam-text">Paste the SMS, email, WhatsApp message or link you received</label>
      <textarea
        id="scam-text"
        className="scam-input"
        value={text}
        onChange={(e) => setText(e.target.value.slice(0, 4000))}
        placeholder="e.g. Your account will be blocked today. Update KYC at …"
        rows={5}
      />
      <div className="scam-actions">
        <span className="scam-examples">
          Try an example:
          {EXAMPLES.map((ex, i) => (
            <button key={ex} onClick={() => { setText(ex); setResult(null); }}>#{i + 1}</button>
          ))}
        </span>
        <button className="tool-primary" onClick={run} disabled={loading || text.trim().length < 8}>
          <FaShieldAlt /> {loading ? 'Checking…' : 'Check message'}
        </button>
      </div>
      <p className="calc-note">Don't paste OTPs, PINs or full card numbers. They're never needed to check a message.</p>

      {result && (
        <motion.div
          className={`scam-result ${result.risk}`}
          initial={{ opacity: 0, y: 16, rotateX: -12 }}
          animate={{ opacity: 1, y: 0, rotateX: 0 }}
          role="status"
        >
          <div className="scam-verdict">
            <span className="scam-icon">{RISK[result.risk].icon}</span>
            <div>
              <h3>{RISK[result.risk].title}</h3>
              <p>{result.verdict}</p>
            </div>
          </div>
          {result.reasons.length > 0 && (
            <>
              <h4>Why</h4>
              <ul>{result.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            </>
          )}
          <h4>What to do</h4>
          <ul>{result.steps.map((s) => <li key={s}>{bold(s)}</li>)}</ul>
          {result.risk !== 'low' && (
            <a className="scam-call" href={`tel:${result.helpline}`}>
              <FaPhoneAlt /> Lost money? Call {result.helpline} (Cyber Crime Helpline)
            </a>
          )}
        </motion.div>
      )}
    </div>
  );
};

export default ScamCheck;
