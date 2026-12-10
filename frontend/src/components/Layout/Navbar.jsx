import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { motion } from 'framer-motion';
import { FaComments, FaNewspaper, FaCalculator } from 'react-icons/fa';
import AccountMenu from './AccountMenu';
import '../../styles/Layout.css';

const LINKS = [
  { to: '/chat', label: 'Chat', icon: <FaComments /> },
  { to: '/tools', label: 'Tools', icon: <FaCalculator /> },
  { to: '/updates', label: 'Updates', icon: <FaNewspaper /> },
];

const Navbar = () => {
  const { pathname } = useLocation();

  return (
    <motion.nav
      className="navbar"
      initial={{ y: -80, opacity: 0, rotateX: -30 }}
      animate={{ y: 0, opacity: 1, rotateX: 0 }}
      transition={{ type: 'spring', stiffness: 110, damping: 16 }}
    >
      <div className="navbar-container">
        <Link to="/chat" className="navbar-brand">
          <span className="brand-logo">
            <span className="brand-coin" aria-hidden="true">
              <span className="brand-coin-inner">₹</span>
            </span>
            <span
              className="status-dot"
              title="BankMitra AI · online"
              aria-label="BankMitra AI online"
              role="img"
            />
          </span>
          <span className="brand-text">
            Bank<span className="brand-accent">Mitra</span>
          </span>
        </Link>

        <div className="navbar-links">
          {LINKS.map((link) => {
            const active = pathname.startsWith(link.to);
            return (
              <Link key={link.to} to={link.to} className={`nav-link ${active ? 'active' : ''}`}>
                {active && (
                  <motion.span
                    layoutId="nav-pill"
                    className="nav-pill"
                    transition={{ type: 'spring', stiffness: 380, damping: 30 }}
                  />
                )}
                <span className="nav-link-content">
                  {link.icon} <span className="nav-label">{link.label}</span>
                </span>
              </Link>
            );
          })}
        </div>

        <AccountMenu />
      </div>
    </motion.nav>
  );
};

export default Navbar;
