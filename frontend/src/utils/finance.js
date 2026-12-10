// Banking formulas (same as backend/services/tools.py, which the chat uses)

export const emi = (principal, annualRate, months) => {
  const r = annualRate / 12 / 100;
  if (!months) return 0;
  if (r === 0) return principal / months;
  const f = (1 + r) ** months;
  return (principal * r * f) / (f - 1);
};

// Fixed deposit, compounded quarterly like most Indian banks
export const fdMaturity = (principal, annualRate, months, perYear = 4) =>
  principal * (1 + annualRate / 100 / perYear) ** ((perYear * months) / 12);

// Recurring deposit: each instalment compounds quarterly for the months it stays in
export const rdMaturity = (monthly, annualRate, months) => {
  const q = annualRate / 400;
  let total = 0;
  for (let i = 0; i < months; i += 1) total += monthly * (1 + q) ** ((months - i) / 3);
  return total;
};

// Largest loan whose EMI keeps all EMIs within the share of income banks allow (FOIR)
export const maxLoan = (monthlyIncome, annualRate, months, existingEmi = 0, foir = 0.5) => {
  const allowed = Math.max(monthlyIncome * foir - existingEmi, 0);
  const r = annualRate / 12 / 100;
  if (r === 0) return { loan: allowed * months, allowedEmi: allowed };
  const f = (1 + r) ** months;
  return { loan: (allowed * (f - 1)) / (r * f), allowedEmi: allowed };
};

// Year-by-year principal / interest / balance for an EMI loan
export const amortization = (principal, annualRate, months) => {
  const r = annualRate / 12 / 100;
  const pay = emi(principal, annualRate, months);
  let balance = principal;
  const years = [];
  for (let m = 1; m <= months; m += 1) {
    const interest = balance * r;
    const towardsPrincipal = pay - interest;
    balance = Math.max(balance - towardsPrincipal, 0);
    const y = Math.ceil(m / 12) - 1;
    if (!years[y]) years[y] = { year: y + 1, principal: 0, interest: 0, balance: 0 };
    years[y].principal += towardsPrincipal;
    years[y].interest += interest;
    years[y].balance = balance;
  }
  return years;
};

// ₹12,34,567 (Indian digit grouping)
export const inr = (value) =>
  `₹${Math.round(Number.isFinite(value) ? value : 0).toLocaleString('en-IN')}`;

// ₹45.2 L / ₹1.2 Cr for big headline numbers
export const inrShort = (value) => {
  const v = Math.round(value || 0);
  if (v >= 1e7) return `₹${(v / 1e7).toFixed(2).replace(/\.?0+$/, '')} Cr`;
  if (v >= 1e5) return `₹${(v / 1e5).toFixed(2).replace(/\.?0+$/, '')} L`;
  return inr(v);
};
