import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { FaUniversity, FaChevronDown, FaCheck } from 'react-icons/fa';
import { chatAPI } from '../../services/api';

export const GENERAL_BANK = 'All Banks (General)';

const BankSelector = ({ selectedBank, onBankSelect }) => {
  const [banks, setBanks] = useState([]);
  const [isOpen, setIsOpen] = useState(false);
  const rootRef = useRef(null);

  useEffect(() => {
    const fetchBanks = async () => {
      try {
        const response = await chatAPI.getBanks();
        setBanks(response.data.banks);
      } catch (error) {
        console.error('Error fetching banks:', error);
      }
    };
    fetchBanks();
  }, []);

  // Close when clicking outside
  useEffect(() => {
    if (!isOpen) return undefined;
    const onDown = (e) => {
      if (rootRef.current && !rootRef.current.contains(e.target)) setIsOpen(false);
    };
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, [isOpen]);

  const handleBankSelect = (bank) => {
    onBankSelect(bank);
    setIsOpen(false);
  };

  const options = [GENERAL_BANK, ...banks];

  return (
    <div className="bank-selector" ref={rootRef}>
      <motion.button
        className={`bank-selector-btn ${selectedBank ? 'has-bank' : ''}`}
        onClick={() => setIsOpen(!isOpen)}
        whileHover={{ y: -2 }}
        whileTap={{ scale: 0.97 }}
      >
        <FaUniversity />
        <span>{selectedBank || 'Select Bank'}</span>
        <motion.span className="chevron" animate={{ rotate: isOpen ? 180 : 0 }}>
          <FaChevronDown />
        </motion.span>
      </motion.button>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            className="bank-dropdown"
            initial={{ opacity: 0, rotateX: -25, y: -10, scale: 0.96 }}
            animate={{ opacity: 1, rotateX: 0, y: 0, scale: 1 }}
            exit={{ opacity: 0, rotateX: -20, y: -8, scale: 0.97 }}
            transition={{ type: 'spring', stiffness: 260, damping: 22 }}
            style={{ transformPerspective: 900, transformOrigin: 'top center' }}
          >
            <div className="bank-list">
              {options.map((bank, index) => (
                <motion.button
                  key={bank}
                  className={`bank-option ${selectedBank === bank ? 'selected' : ''}`}
                  onClick={() => handleBankSelect(bank)}
                  initial={{ opacity: 0, x: -12 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: index * 0.02 }}
                >
                  <span>{bank}</span>
                  {selectedBank === bank && <FaCheck className="bank-check" />}
                </motion.button>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

export default BankSelector;
