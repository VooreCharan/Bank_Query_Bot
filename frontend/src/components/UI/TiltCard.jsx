import React from 'react';
import { motion, useMotionValue, useSpring, useTransform, useMotionTemplate } from 'framer-motion';

/*
 * A card that tilts toward the cursor in 3D with a moving light glare.
 * `as` picks the element ("div", "button", "a"). Entry animation props
 * (initial/animate/exit/transition) run on an outer wrapper so they never
 * fight the tilt springs; everything else goes to the card itself.
 */
const TiltCard = ({
  as = 'div',
  max = 12,
  className = '',
  children,
  style,
  initial,
  animate,
  exit,
  transition,
  ...props
}) => {
  const Component = motion[as];
  const x = useMotionValue(0);
  const y = useMotionValue(0);
  const spring = { stiffness: 220, damping: 20, mass: 0.6 };
  const rotateX = useSpring(useTransform(y, [-0.5, 0.5], [max, -max]), spring);
  const rotateY = useSpring(useTransform(x, [-0.5, 0.5], [-max, max]), spring);
  const glareX = useTransform(x, [-0.5, 0.5], ['0%', '100%']);
  const glareY = useTransform(y, [-0.5, 0.5], ['0%', '100%']);
  const glare = useMotionTemplate`radial-gradient(circle at ${glareX} ${glareY}, rgba(255,255,255,0.22), transparent 55%)`;

  const handleMove = (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    x.set((e.clientX - rect.left) / rect.width - 0.5);
    y.set((e.clientY - rect.top) / rect.height - 0.5);
  };
  const handleLeave = () => {
    x.set(0);
    y.set(0);
  };

  const card = (
    <Component
      className={`tilt-card ${className}`}
      style={{ rotateX, rotateY, transformPerspective: 900, ...style }}
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
      {...props}
    >
      {children}
      <motion.span className="tilt-glare" style={{ background: glare }} aria-hidden="true" />
    </Component>
  );

  if (initial === undefined && animate === undefined) return card;

  return (
    <motion.div
      className="tilt-wrap"
      initial={initial}
      animate={animate}
      exit={exit}
      transition={transition}
      style={{ transformPerspective: 1000 }}
    >
      {card}
    </motion.div>
  );
};

export default TiltCard;
