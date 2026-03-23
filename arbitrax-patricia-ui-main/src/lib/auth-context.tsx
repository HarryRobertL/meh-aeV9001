
import React, { createContext, useContext, useState, useEffect } from 'react';

export interface User {
  id: string;
  address: string;
  role: 'admin' | 'user' | 'viewer' | 'collaborator' | 'investor';
  name?: string;
  email?: string;
  kycStatus: 'pending' | 'verified' | 'rejected';
  subscriptionTier: 'basic' | 'pro' | 'enterprise';
  connectedAt: Date;
}

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isAdmin: boolean;
  login: (provider: 'metamask' | 'coinbase') => Promise<void>;
  logout: () => void;
  loading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Check for existing session
    const savedUser = localStorage.getItem('arbitrax_user');
    if (savedUser) {
      setUser(JSON.parse(savedUser));
    }
    setLoading(false);
  }, []);

  const login = async (provider: 'metamask' | 'coinbase') => {
    setLoading(true);
    try {
      // Simulate wallet connection
      await new Promise(resolve => setTimeout(resolve, 1000));
      
      const mockUser: User = {
        id: `user_${Date.now()}`,
        address: '0x742d35Cc6648C98A227Bb8D3BFc4C6e2',
        role: 'admin', // Default to admin for demo
        name: 'Demo User',
        email: 'demo@arbitrax.ai',
        kycStatus: 'verified',
        subscriptionTier: 'pro',
        connectedAt: new Date()
      };

      setUser(mockUser);
      localStorage.setItem('arbitrax_user', JSON.stringify(mockUser));
    } catch (error) {
      console.error('Login failed:', error);
    } finally {
      setLoading(false);
    }
  };

  const logout = () => {
    setUser(null);
    localStorage.removeItem('arbitrax_user');
  };

  const value = {
    user,
    isAuthenticated: !!user,
    isAdmin: user?.role === 'admin',
    login,
    logout,
    loading
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
