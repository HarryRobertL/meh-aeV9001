
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/lib/auth-context';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Bot, Wallet } from 'lucide-react';

const Login = () => {
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleWalletConnect = async (provider: 'metamask' | 'coinbase') => {
    setLoading(true);
    try {
      await login(provider);
      navigate('/dashboard');
    } catch (error) {
      console.error('Login failed:', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 to-purple-50 p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center space-y-4">
          <div className="mx-auto w-16 h-16 rounded-2xl flex items-center justify-center">
            <img src="/SVG.png" alt="ArbitraX Logo" className="h-16 w-16" />
          </div>
          <div>
            <CardTitle className="text-2xl font-ubuntu font-medium">Welcome to ArbitraX</CardTitle>
            <CardDescription className="text-center mt-2">
              AI-Powered Trading Automation Platform
            </CardDescription>
          </div>
          <div className="flex justify-center">
            <Badge variant="secondary" className="bg-green-100 text-green-800">
              Patricia AI Ready
            </Badge>
          </div>
        </CardHeader>
        
        <CardContent className="space-y-4">
          <div className="space-y-3">
            <Button
              onClick={() => handleWalletConnect('metamask')}
              disabled={loading}
              className="w-full h-12 text-left flex items-center gap-3"
              variant="outline"
            >
              <div className="w-8 h-8 bg-orange-100 rounded-lg flex items-center justify-center">
                <Wallet className="h-5 w-5 text-orange-600" />
              </div>
              <div className="flex-1">
                <div className="font-medium">Connect MetaMask</div>
                <div className="text-xs text-muted-foreground">Most popular web3 wallet</div>
              </div>
            </Button>
            
            <Button
              onClick={() => handleWalletConnect('coinbase')}
              disabled={loading}
              className="w-full h-12 text-left flex items-center gap-3"
              variant="outline"
            >
              <div className="w-8 h-8 bg-blue-100 rounded-lg flex items-center justify-center">
                <Wallet className="h-5 w-5 text-blue-600" />
              </div>
              <div className="flex-1">
                <div className="font-medium">Connect Coinbase Wallet</div>
                <div className="text-xs text-muted-foreground">Secure and user-friendly</div>
              </div>
            </Button>
          </div>
          
          <div className="text-center text-sm text-muted-foreground space-y-2">
            <p>
              By connecting your wallet, you agree to our Terms of Service and Privacy Policy.
            </p>
            <p className="text-xs">
              🔒 Your wallet connection is secure and encrypted
            </p>
          </div>
          
          {/* Demo Features */}
          <div className="border-t pt-4 space-y-2">
            <h4 className="font-medium text-sm font-ubuntu font-medium">Platform Features:</h4>
            <ul className="text-xs text-muted-foreground space-y-1">
              <li>• 10 AI-powered trading strategies</li>
              <li>• Real-time arbitrage opportunities</li>
              <li>• Cross-exchange trading automation</li>
              <li>• Patricia AI strategy optimization</li>
              <li>• Comprehensive risk management</li>
            </ul>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default Login;
