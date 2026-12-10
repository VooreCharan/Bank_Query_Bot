import React from 'react';
import { motion } from 'framer-motion';
import TiltCard from '../UI/TiltCard';
import { FaExternalLinkAlt, FaNewspaper } from 'react-icons/fa';

const UpdateCard = ({ update, index }) => {
  const getCategoryColor = (category) => {
    const colors = {
      loans: '#3ee6c4',
      rbi: '#5b8cff',
      farmers: '#f5c26b',
      insurance: '#c58bff',
      general: '#9fb0d9',
    };
    return colors[category] || colors.general;
  };

  return (
    <TiltCard
      className="update-card"
      max={9}
      initial={{ opacity: 0, y: 50, rotateX: 25 }}
      animate={{ opacity: 1, y: 0, rotateX: 0 }}
      transition={{ delay: Math.min(index, 12) * 0.06, type: 'spring', stiffness: 110, damping: 16 }}
      style={{ '--badge': getCategoryColor(update.category) }}
    >
      <div className="update-category-badge">
        {update.category}
      </div>

      <div className="update-content">
        <div className="update-icon">
          <FaNewspaper size={24} />
        </div>
        <h3 className="update-title">{update.title}</h3>
        <p className="update-description">{update.description}</p>

        {update.url && (
          <motion.a
            href={update.url}
            target="_blank"
            rel="noopener noreferrer"
            className="update-link"
            whileHover={{ scale: 1.05 }}
          >
            <FaExternalLinkAlt /> Read More
          </motion.a>
        )}
      </div>
    </TiltCard>
  );
};

export default UpdateCard;
