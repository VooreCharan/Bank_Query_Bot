import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { FaSync } from 'react-icons/fa';
import { updatesAPI } from '../../services/api';
import UpdateCard from './UpdateCard';
import '../../styles/Updates.css';

const LatestUpdates = () => {
  const [updates, setUpdates] = useState([]);
  const [categories, setCategories] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchCategories();
    fetchUpdates();
  }, []);

  useEffect(() => {
    fetchUpdates();
  }, [selectedCategory]);

  const fetchCategories = async () => {
    try {
      const response = await updatesAPI.getCategories();
      setCategories(response.data.categories);
    } catch (error) {
      console.error('Error fetching categories:', error);
    }
  };

  const fetchUpdates = async () => {
    setLoading(true);
    try {
      const response = await updatesAPI.getUpdates({
        category: selectedCategory,
        limit: 20,
      });
      setUpdates(response.data.updates);
    } catch (error) {
      console.error('Error fetching updates:', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="updates-container">
      <motion.div
        className="updates-header"
        initial={{ opacity: 0, y: 30, rotateX: 15 }}
        animate={{ opacity: 1, y: 0, rotateX: 0 }}
        transition={{ type: 'spring', stiffness: 110, damping: 16 }}
      >
        <div>
          <span className="updates-eyebrow">Live feed</span>
          <h1>
            Latest <span className="gradient-text">banking updates</span>
          </h1>
          <p className="updates-subtitle">RBI policy, loans, farmer schemes and insurance news, refreshed from the web.</p>
        </div>
        <motion.button
          className="refresh-btn"
          onClick={fetchUpdates}
          whileHover={{ y: -2 }}
          whileTap={{ scale: 0.95 }}
          disabled={loading}
        >
          <FaSync className={loading ? 'spin' : ''} /> Refresh
        </motion.button>
      </motion.div>

      <div className="category-filters">
        {categories.map((category) => (
          <motion.button
            key={category.id}
            className={`category-btn ${
              selectedCategory === category.id ? 'active' : ''
            }`}
            onClick={() => setSelectedCategory(category.id)}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
          >
            {category.name}
          </motion.button>
        ))}
      </div>

      <div className="updates-grid">
        {loading ? (
          Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="update-skeleton" style={{ animationDelay: `${i * 0.1}s` }} />
          ))
        ) : updates.length > 0 ? (
          updates.map((update, index) => (
            <UpdateCard key={index} update={update} index={index} />
          ))
        ) : (
          <div className="no-updates">No updates available</div>
        )}
      </div>
    </div>
  );
};

export default LatestUpdates;
