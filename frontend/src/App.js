import React, { Suspense, lazy } from 'react';
import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
  useLocation,
} from 'react-router-dom';
import { AnimatePresence, MotionConfig, motion } from 'framer-motion';
import { ToastContainer } from 'react-toastify';
import 'react-toastify/dist/ReactToastify.css';
import { AuthProvider, useAuth } from './context/AuthContext';
import ChatInterface from './components/Chat/ChatInterface';
import LatestUpdates from './components/Updates/LatestUpdates';
import ToolsPage from './components/Tools/ToolsPage';
import Navbar from './components/Layout/Navbar';
import AuthModal from './components/Auth/AuthModal';
import './styles/App.css';

// three.js is large: load the 3D backdrop after the UI is on screen
const Background3D = lazy(() => import('./components/Scene/Background3D'));

const CoinLoader = ({ label }) => (
  <div className="loading-screen">
    <div className="coin-loader" aria-hidden="true">
      <div className="coin-face coin-front">₹</div>
      <div className="coin-face coin-back">₹</div>
    </div>
    {label && <p>{label}</p>}
  </div>
);

const pageMotion = {
  initial: { opacity: 0, y: 40, rotateX: 10, scale: 0.97 },
  animate: { opacity: 1, y: 0, rotateX: 0, scale: 1 },
  exit: { opacity: 0, y: -30, rotateX: -8, scale: 0.98 },
  transition: { type: 'spring', stiffness: 120, damping: 20 },
};

const Page = ({ children }) => (
  <motion.main className="page" {...pageMotion}>
    {children}
  </motion.main>
);

const AnimatedRoutes = () => {
  const location = useLocation();
  return (
    <AnimatePresence mode="wait">
      <Routes location={location} key={location.pathname}>
        <Route path="/chat" element={<Page><ChatInterface /></Page>} />
        <Route path="/tools" element={<Page><ToolsPage /></Page>} />
        <Route path="/updates" element={<Page><LatestUpdates /></Page>} />
        <Route path="*" element={<Navigate to="/chat" replace />} />
      </Routes>
    </AnimatePresence>
  );
};

const AppLayout = () => {
  const { isAuthenticated, loading, error, retry } = useAuth();

  if (loading) {
    return <CoinLoader label="Opening BankMitra…" />;
  }

  if (!isAuthenticated) {
    return (
      <div className="loading-screen">
        <p>{error || 'Something went wrong.'}</p>
        <button className="retry-btn" onClick={retry}>Retry</button>
      </div>
    );
  }

  return (
    <>
      <Navbar />
      <AnimatedRoutes />
      <AuthModal />
    </>
  );
};

function App() {
  return (
    <MotionConfig reducedMotion="user">
    <AuthProvider>
      <Router>
        <Suspense fallback={null}>
          <Background3D />
        </Suspense>
        <div className="app">
          <AppLayout />
          <ToastContainer
            position="top-right"
            autoClose={3000}
            newestOnTop
            closeOnClick
            pauseOnFocusLoss
            draggable
            pauseOnHover
            theme="dark"
          />
        </div>
      </Router>
    </AuthProvider>
    </MotionConfig>
  );
}

export default App;
