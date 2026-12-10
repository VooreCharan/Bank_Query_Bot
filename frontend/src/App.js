import React from 'react';
import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
} from 'react-router-dom';
import { ToastContainer } from 'react-toastify';
import 'react-toastify/dist/ReactToastify.css';
import { AuthProvider, useAuth } from './context/AuthContext';
import ChatInterface from './components/Chat/ChatInterface';
import LatestUpdates from './components/Updates/LatestUpdates';
import Navbar from './components/Layout/Navbar';
import './styles/App.css';

const AppLayout = ({ children }) => {
  const { isAuthenticated, loading, error, retry } = useAuth();

  if (loading) {
    return <div className="loading-screen">Loading...</div>;
  }

  if (!isAuthenticated) {
    return (
      <div className="loading-screen">
        <p>{error || 'Something went wrong.'}</p>
        <button onClick={retry}>Retry</button>
      </div>
    );
  }

  return (
    <>
      <Navbar />
      {children}
    </>
  );
};

function App() {
  return (
    <AuthProvider>
      <Router>
        <div className="app">
          <Routes>
            <Route
              path="/chat"
              element={
                <AppLayout>
                  <ChatInterface />
                </AppLayout>
              }
            />
            <Route
              path="/updates"
              element={
                <AppLayout>
                  <LatestUpdates />
                </AppLayout>
              }
            />
            <Route path="*" element={<Navigate to="/chat" replace />} />
          </Routes>
          <ToastContainer
            position="top-right"
            autoClose={3000}
            hideProgressBar={false}
            newestOnTop
            closeOnClick
            rtl={false}
            pauseOnFocusLoss
            draggable
            pauseOnHover
          />
        </div>
      </Router>
    </AuthProvider>
  );
}

export default App;
