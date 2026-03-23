
import React, { createContext, useContext, useState, useEffect } from 'react';
import { patricia, PatriciaState, PatriciaDecision } from './patricia';

interface PatriciaContextType {
  state: PatriciaState;
  makeDecision: (volatility: number, sentiment: number, roi: number) => PatriciaDecision;
  toggleActive: () => boolean;
  liveFeed: string[];
  refreshFeed: () => void;
}

const PatriciaContext = createContext<PatriciaContextType | undefined>(undefined);

export const PatriciaProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [state, setState] = useState(patricia.getState());
  const [liveFeed, setLiveFeed] = useState<string[]>([]);

  const makeDecision = (volatility: number, sentiment: number, roi: number) => {
    const decision = patricia.makeDecision(volatility, sentiment, roi);
    setState(patricia.getState());
    return decision;
  };

  const toggleActive = () => {
    const isActive = patricia.toggleActive();
    setState(patricia.getState());
    return isActive;
  };

  const refreshFeed = () => {
    setLiveFeed(patricia.generateLiveFeed());
  };

  useEffect(() => {
    // Initialize feed
    refreshFeed();
    
    // Simulate Patricia making decisions every 30 seconds
    const interval = setInterval(() => {
      const volatility = Math.random();
      const sentiment = Math.random();
      const roi = Math.random() * 0.1;
      
      makeDecision(volatility, sentiment, roi);
      refreshFeed();
    }, 30000);

    return () => clearInterval(interval);
  }, []);

  const value = {
    state,
    makeDecision,
    toggleActive,
    liveFeed,
    refreshFeed
  };

  return <PatriciaContext.Provider value={value}>{children}</PatriciaContext.Provider>;
};

export const usePatricia = () => {
  const context = useContext(PatriciaContext);
  if (context === undefined) {
    throw new Error('usePatricia must be used within a PatriciaProvider');
  }
  return context;
};
