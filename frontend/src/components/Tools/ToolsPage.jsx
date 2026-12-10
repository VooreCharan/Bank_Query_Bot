import React, { useMemo } from 'react';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  FaCalculator, FaPiggyBank, FaCoins, FaUserCheck, FaBalanceScale, FaShieldAlt,
} from 'react-icons/fa';
import { EmiCalculator, FdCalculator, RdCalculator, EligibilityCalculator } from './Calculators';
import CompareBanks from './CompareBanks';
import ScamCheck from './ScamCheck';
import '../../styles/Tools.css';

export const TOOLS = [
  { id: 'emi', label: 'EMI', title: 'Loan EMI calculator', icon: <FaCalculator /> },
  { id: 'fd', label: 'FD', title: 'Fixed deposit calculator', icon: <FaPiggyBank /> },
  { id: 'rd', label: 'RD', title: 'Recurring deposit calculator', icon: <FaCoins /> },
  { id: 'eligibility', label: 'Loan eligibility', title: 'How much loan can I get?', icon: <FaUserCheck /> },
  { id: 'compare', label: 'Compare banks', title: 'Compare banks side by side', icon: <FaBalanceScale /> },
  { id: 'scam', label: 'Scam check', title: 'Is this message a scam?', icon: <FaShieldAlt /> },
];

const ToolsPage = () => {
  const [search] = useSearchParams();
  const navigate = useNavigate();
  const location = useLocation();
  const tab = TOOLS.some((t) => t.id === search.get('tab')) ? search.get('tab') : 'emi';
  const current = TOOLS.find((t) => t.id === tab);

  // Values passed from chat, e.g. /tools?tab=emi&amount=2500000&rate=8.5&months=240
  const params = useMemo(() => {
    const num = (k) => {
      const v = parseFloat(search.get(k));
      return Number.isFinite(v) && v > 0 ? v : undefined;
    };
    return { amount: num('amount'), rate: num('rate'), months: num('months') };
  }, [search]);

  const select = (id) => navigate(`/tools?tab=${id}`, { replace: true });

  return (
    <div className="tools-container">
      <header className="updates-header tools-header">
        <div>
          <span className="updates-eyebrow">Money tools</span>
          <h1>
            Smart <span className="gradient-text">banking tools</span>
          </h1>
          <p className="updates-subtitle">
            Work out EMIs and deposit returns, see how much loan you can get, compare banks, and check
            suspicious messages before you click.
          </p>
        </div>
      </header>

      <div className="tool-tabs" role="tablist" aria-label="Tools">
        {TOOLS.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            className={`tool-tab ${tab === t.id ? 'active' : ''}`}
            onClick={() => select(t.id)}
          >
            {tab === t.id && <motion.span layoutId="tool-pill" className="tool-pill" />}
            <span className="tool-tab-content">{t.icon} {t.label}</span>
          </button>
        ))}
      </div>

      <AnimatePresence mode="wait">
        <motion.section
          key={tab + location.key}
          className="tool-panel"
          role="tabpanel"
          aria-label={current.title}
          initial={{ opacity: 0, y: 18, rotateX: 8 }}
          animate={{ opacity: 1, y: 0, rotateX: 0 }}
          exit={{ opacity: 0, y: -12 }}
          transition={{ type: 'spring', stiffness: 140, damping: 20 }}
        >
          <h2 className="tool-title">{current.icon} {current.title}</h2>
          {tab === 'emi' && <EmiCalculator params={params} />}
          {tab === 'fd' && <FdCalculator params={params} />}
          {tab === 'rd' && <RdCalculator params={params} />}
          {tab === 'eligibility' && <EligibilityCalculator params={params} />}
          {tab === 'compare' && <CompareBanks initialBank={location.state?.bank} />}
          {tab === 'scam' && <ScamCheck initialText={location.state?.text || ''} />}
        </motion.section>
      </AnimatePresence>
    </div>
  );
};

export default ToolsPage;
