import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { FaComments, FaNewspaper } from 'react-icons/fa';
import '../../styles/Layout.css';

const Navbar = () => {
  return (
    <motion.nav
      className="navbar"
      initial={{ y: -100 }}
      animate={{ y: 0 }}
      transition={{ duration: 0.5 }}
    >
      <div className="navbar-container">
        <Link to="/chat" className="navbar-brand">
          <motion.h1 whileHover={{ scale: 1.05 }}>🏦 Banking Assistant</motion.h1>
        </Link>

        <div className="navbar-links">
          <Link to="/chat" className="nav-link">
            <FaComments /> Chat
          </Link>
          <Link to="/updates" className="nav-link">
            <FaNewspaper /> Updates
          </Link>
        </div>
      </div>
    </motion.nav>
  );
};

export default Navbar;
