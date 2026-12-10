import React, { useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { FaChevronDown } from 'react-icons/fa';
import { emi, fdMaturity, rdMaturity, maxLoan, amortization, inr, inrShort } from '../../utils/finance';

const clamp = (v, min, max) => Math.min(Math.max(v, min), max);

// A labelled number box with a slider under it
const Field = ({ id, label, value, onChange, min, max, step, prefix, suffix, hint }) => {
  const [text, setText] = useState(null); // what's typed, while the box has focus
  const commit = (raw) => {
    const n = parseFloat(String(raw).replace(/[,₹\s]/g, ''));
    if (Number.isFinite(n)) onChange(clamp(n, min, max));
    setText(null);
  };
  return (
    <div className="calc-field">
      <div className="calc-field-top">
        <label htmlFor={id}>{label}</label>
        <div className="calc-input">
          {prefix && <span>{prefix}</span>}
          <input
            id={id}
            inputMode="decimal"
            value={text ?? (prefix === '₹' ? Math.round(value).toLocaleString('en-IN') : value)}
            onChange={(e) => setText(e.target.value)}
            onFocus={(e) => { setText(String(value)); requestAnimationFrame(() => e.target.select()); }}
            onBlur={(e) => commit(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && e.currentTarget.blur()}
          />
          {suffix && <span>{suffix}</span>}
        </div>
      </div>
      <input
        type="range"
        className="calc-range"
        aria-label={label}
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        style={{ '--fill': `${((value - min) / (max - min)) * 100}%` }}
      />
      {hint && <p className="calc-hint">{hint}</p>}
    </div>
  );
};

// Two-part bar (e.g. principal vs interest) with a legend
const SplitBar = ({ parts }) => {
  const total = parts.reduce((s, p) => s + p.value, 0) || 1;
  return (
    <div className="split">
      <div className="split-bar" role="img" aria-label={parts.map((p) => `${p.label} ${inr(p.value)}`).join(', ')}>
        {parts.map((p) => (
          <motion.span
            key={p.label}
            className={`split-seg ${p.tone}`}
            initial={{ width: 0 }}
            animate={{ width: `${(p.value / total) * 100}%` }}
            transition={{ type: 'spring', stiffness: 90, damping: 18 }}
          />
        ))}
      </div>
      <div className="split-legend">
        {parts.map((p) => (
          <span key={p.label}><i className={p.tone} />{p.label} <b>{inr(p.value)}</b></span>
        ))}
      </div>
    </div>
  );
};

const Result = ({ main, label, rows, children }) => (
  <div className="calc-result">
    <p className="calc-result-label">{label}</p>
    <motion.p key={main} className="calc-result-main" initial={{ opacity: 0.4, y: 6 }} animate={{ opacity: 1, y: 0 }}>
      {main}
    </motion.p>
    <dl className="calc-rows">
      {rows.map(([k, v]) => (
        <div key={k}><dt>{k}</dt><dd>{v}</dd></div>
      ))}
    </dl>
    {children}
  </div>
);

const tenureFrom = (params, fallbackYears) =>
  params.months ? clamp(params.months / 12, 0.5, 30) : fallbackYears;

export const EmiCalculator = ({ params = {} }) => {
  const [amount, setAmount] = useState(clamp(params.amount || 2000000, 10000, 50000000));
  const [rate, setRate] = useState(clamp(params.rate || 8.5, 1, 30));
  const [years, setYears] = useState(tenureFrom(params, 20));
  const [showTable, setShowTable] = useState(false);
  const months = Math.round(years * 12);
  const monthly = emi(amount, rate, months);
  const total = monthly * months;
  const schedule = useMemo(() => amortization(amount, rate, months), [amount, rate, months]);

  return (
    <div className="calc">
      <div className="calc-inputs">
        <Field id="emi-amount" label="Loan amount" prefix="₹" value={amount} onChange={setAmount}
          min={10000} max={50000000} step={10000} />
        <Field id="emi-rate" label="Interest rate (yearly)" suffix="%" value={rate} onChange={setRate}
          min={1} max={30} step={0.05} />
        <Field id="emi-years" label="Tenure" suffix="years" value={years} onChange={setYears}
          min={0.5} max={30} step={0.5} />
      </div>
      <Result label="Monthly EMI" main={inr(monthly)} rows={[
        ['Total interest', inr(total - amount)],
        ['Total payment', inr(total)],
      ]}>
        <SplitBar parts={[
          { label: 'Principal', value: amount, tone: 'teal' },
          { label: 'Interest', value: total - amount, tone: 'gold' },
        ]} />
      </Result>
      <div className="calc-wide">
        <button className="calc-toggle" onClick={() => setShowTable((v) => !v)} aria-expanded={showTable}>
          Year-by-year breakdown <FaChevronDown className={showTable ? 'up' : ''} />
        </button>
        {showTable && (
          <div className="md-table-wrap calc-table">
            <table>
              <thead><tr><th>Year</th><th>Principal paid</th><th>Interest paid</th><th>Balance</th></tr></thead>
              <tbody>
                {schedule.map((y) => (
                  <tr key={y.year}><td>{y.year}</td><td>{inr(y.principal)}</td><td>{inr(y.interest)}</td><td>{inr(y.balance)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export const FdCalculator = ({ params = {} }) => {
  const [amount, setAmount] = useState(clamp(params.amount || 100000, 1000, 20000000));
  const [rate, setRate] = useState(clamp(params.rate || 7, 1, 15));
  const [years, setYears] = useState(tenureFrom(params, 3));
  const value = fdMaturity(amount, rate, Math.round(years * 12));
  return (
    <div className="calc">
      <div className="calc-inputs">
        <Field id="fd-amount" label="Deposit amount" prefix="₹" value={amount} onChange={setAmount}
          min={1000} max={20000000} step={1000} />
        <Field id="fd-rate" label="Interest rate (yearly)" suffix="%" value={rate} onChange={setRate}
          min={1} max={15} step={0.05} hint="Senior citizens usually get 0.25–0.75% more." />
        <Field id="fd-years" label="Tenure" suffix="years" value={years} onChange={setYears}
          min={0.5} max={10} step={0.5} />
      </div>
      <Result label="Maturity amount" main={inr(value)} rows={[
        ['Interest earned', inr(value - amount)],
        ['Compounding', 'Quarterly'],
      ]}>
        <SplitBar parts={[
          { label: 'Deposit', value: amount, tone: 'teal' },
          { label: 'Interest', value: value - amount, tone: 'gold' },
        ]} />
        <p className="calc-note">Interest above ₹40,000 a year (₹50,000 for seniors) may have TDS deducted.</p>
      </Result>
    </div>
  );
};

export const RdCalculator = ({ params = {} }) => {
  const [monthly, setMonthly] = useState(clamp(params.amount || 5000, 100, 500000));
  const [rate, setRate] = useState(clamp(params.rate || 6.5, 1, 15));
  const [years, setYears] = useState(tenureFrom(params, 2));
  const months = Math.round(years * 12);
  const value = rdMaturity(monthly, rate, months);
  const paid = monthly * months;
  return (
    <div className="calc">
      <div className="calc-inputs">
        <Field id="rd-monthly" label="Monthly deposit" prefix="₹" value={monthly} onChange={setMonthly}
          min={100} max={500000} step={100} />
        <Field id="rd-rate" label="Interest rate (yearly)" suffix="%" value={rate} onChange={setRate}
          min={1} max={15} step={0.05} />
        <Field id="rd-years" label="Tenure" suffix="years" value={years} onChange={setYears}
          min={0.5} max={10} step={0.5} />
      </div>
      <Result label="Maturity amount" main={inr(value)} rows={[
        ['You deposit', inr(paid)],
        ['Interest earned', inr(value - paid)],
      ]}>
        <SplitBar parts={[
          { label: 'Deposits', value: paid, tone: 'teal' },
          { label: 'Interest', value: value - paid, tone: 'gold' },
        ]} />
      </Result>
    </div>
  );
};

export const EligibilityCalculator = ({ params = {} }) => {
  const [income, setIncome] = useState(clamp(params.amount || 75000, 10000, 2000000));
  const [existing, setExisting] = useState(0);
  const [rate, setRate] = useState(clamp(params.rate || 8.5, 1, 30));
  const [years, setYears] = useState(tenureFrom(params, 20));
  const { loan, allowedEmi } = maxLoan(income, rate, Math.round(years * 12), existing);
  return (
    <div className="calc">
      <div className="calc-inputs">
        <Field id="el-income" label="Monthly take-home income" prefix="₹" value={income} onChange={setIncome}
          min={10000} max={2000000} step={1000} />
        <Field id="el-existing" label="Existing EMIs per month" prefix="₹" value={existing} onChange={setExisting}
          min={0} max={1000000} step={500} />
        <Field id="el-rate" label="Interest rate (yearly)" suffix="%" value={rate} onChange={setRate}
          min={1} max={30} step={0.05} />
        <Field id="el-years" label="Tenure" suffix="years" value={years} onChange={setYears}
          min={1} max={30} step={1} />
      </div>
      <Result label="You may be eligible for about" main={inrShort(loan)} rows={[
        ['Exact estimate', inr(loan)],
        ['EMI you can afford', inr(allowedEmi)],
      ]}>
        <p className="calc-note">
          Estimate using the common rule that all EMIs stay within 50% of income. Banks also check your
          credit score, age, job and property value, so the final amount can differ.
        </p>
      </Result>
    </div>
  );
};
