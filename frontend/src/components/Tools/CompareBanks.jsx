import React, { useEffect, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { FaBalanceScale, FaExternalLinkAlt } from 'react-icons/fa';
import { toast } from 'react-toastify';
import { toolsAPI } from '../../services/api';

const MD = {
  a: ({ node, children, ...props }) => <a {...props} target="_blank" rel="noopener noreferrer">{children}</a>,
  table: ({ node, ...props }) => <div className="md-table-wrap"><table {...props} /></div>,
};

const CompareBanks = ({ initialBank }) => {
  const [options, setOptions] = useState({ banks: [], topics: [] });
  const [picked, setPicked] = useState(initialBank ? [initialBank] : []);
  const [topic, setTopic] = useState('Home loan');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    toolsAPI.compareOptions().then((r) => setOptions(r.data)).catch(() => {});
  }, []);

  const toggle = (bank) => {
    setPicked((list) => {
      if (list.includes(bank)) return list.filter((b) => b !== bank);
      if (list.length >= 3) {
        toast.info('You can compare up to 3 banks.');
        return list;
      }
      return [...list, bank];
    });
  };

  const run = async () => {
    setLoading(true);
    setResult(null);
    try {
      const response = await toolsAPI.compare({ banks: picked, topic });
      setResult(response.data);
    } catch (e) {
      toast.error(e.response?.data?.error || 'Could not compare right now.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="compare">
      <div className="compare-controls">
        <p className="tool-step">1. Pick 2 or 3 banks</p>
        <div className="compare-banks" role="group" aria-label="Banks to compare">
          {options.banks.map((bank) => (
            <button
              key={bank}
              className={`compare-chip ${picked.includes(bank) ? 'on' : ''}`}
              onClick={() => toggle(bank)}
              aria-pressed={picked.includes(bank)}
            >
              {bank}
            </button>
          ))}
        </div>
        <p className="tool-step">2. What do you want to compare?</p>
        <div className="compare-topic">
          <select value={options.topics.includes(topic) ? topic : '__custom'}
            onChange={(e) => setTopic(e.target.value === '__custom' ? '' : e.target.value)}
            aria-label="Topic">
            {options.topics.map((t) => <option key={t} value={t}>{t}</option>)}
            <option value="__custom">Something else…</option>
          </select>
          {!options.topics.includes(topic) && (
            <input value={topic} maxLength={80} onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. Gold loan" aria-label="Custom topic" />
          )}
          <button className="tool-primary" onClick={run}
            disabled={loading || picked.length < 2 || topic.trim().length < 3}>
            <FaBalanceScale /> {loading ? 'Comparing…' : 'Compare'}
          </button>
        </div>
      </div>

      {loading && <div className="compare-loading"><span className="auth-spinner" /> Checking the latest details for {picked.join(', ')}…</div>}

      {result && (
        <div className="compare-result message-text">
          <ReactMarkdown remarkPlugins={[remarkGfm]} components={MD}>{result.answer}</ReactMarkdown>
          {result.sources?.length > 0 && (
            <div className="message-sources">
              <p className="sources-title">Sources:</p>
              <div className="sources-list">
                {result.sources.map((s) => (
                  <a key={s.link} href={s.link} target="_blank" rel="noopener noreferrer" className="source-link">
                    <FaExternalLinkAlt size={12} /> <span>{s.title}</span>
                  </a>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default CompareBanks;
